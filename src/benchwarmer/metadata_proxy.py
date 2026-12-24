"""Offline-first metadata proxy with local SQLite cache (pure Python stdlib)."""

from __future__ import annotations

import json
import os
import sqlite3
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import TYPE_CHECKING, Any, Dict, Optional

from benchwarmer.contracts import QUANT_BITS_MAP

if TYPE_CHECKING:
    from benchwarmer.api import BenchWarmer

DEFAULT_TTL_SECONDS = 7 * 24 * 3600  # 7 days
CACHE_DB_FILENAME = "metadata_cache.sqlite"
HF_MODELS_API_BASE = "https://huggingface.co/api/models/"


def get_cache_db_path() -> Path:
    """Resolve user-writable path for the local SQLite metadata cache."""
    override = os.environ.get("BENCHWARMER_CACHE_DIR", "").strip()
    base = Path(override).expanduser() if override else (Path.home() / ".auracore" / "benchwarmer")
    return base / CACHE_DB_FILENAME


def _compute_estimated_vram_gb(params_b: Optional[float]) -> Dict[str, float]:
    """Compute estimated VRAM GB across all quantization keys using BenchWarmer math."""
    out: Dict[str, float] = {}
    for quant_key, bits in QUANT_BITS_MAP.items():
        if params_b is not None:
            out[quant_key] = (params_b * (bits / 8.0)) * 1.15
        else:
            out[quant_key] = 0.0
    return out


def _open_cache_conn(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS model_metadata_cache (
            model_id TEXT PRIMARY KEY,
            payload_json TEXT NOT NULL,
            fetched_at REAL NOT NULL
        )
        """
    )
    return conn


def _read_cache(model_id: str, ttl_seconds: float) -> Optional[Dict[str, Any]]:
    db_path = get_cache_db_path()
    if not db_path.is_file():
        return None
    try:
        conn = _open_cache_conn(db_path)
        try:
            row = conn.execute(
                "SELECT payload_json, fetched_at FROM model_metadata_cache WHERE LOWER(model_id) = LOWER(?) LIMIT 1",
                (model_id,),
            ).fetchone()
        finally:
            conn.close()
    except (sqlite3.Error, OSError):
        return None

    if not row:
        return None
    payload_json, fetched_at = row
    if (time.time() - float(fetched_at)) > ttl_seconds:
        return None
    try:
        data = json.loads(payload_json)
    except (json.JSONDecodeError, TypeError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    data["source"] = "proxy_cache"
    return data


def _write_cache(model_id: str, payload: Dict[str, Any]) -> None:
    db_path = get_cache_db_path()
    to_store = dict(payload)
    to_store.pop("source", None)
    try:
        conn = _open_cache_conn(db_path)
        try:
            conn.execute(
                """
                INSERT INTO model_metadata_cache (model_id, payload_json, fetched_at)
                VALUES (?, ?, ?)
                ON CONFLICT(model_id) DO UPDATE SET
                    payload_json = excluded.payload_json,
                    fetched_at = excluded.fetched_at
                """,
                (model_id, json.dumps(to_store), time.time()),
            )
            conn.commit()
        finally:
            conn.close()
    except (sqlite3.Error, OSError):
        return


def _extract_hf_metadata(model_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
    safetensors = data.get("safetensors") if isinstance(data.get("safetensors"), dict) else {}
    gguf = data.get("gguf") if isinstance(data.get("gguf"), dict) else {}
    config = data.get("config") if isinstance(data.get("config"), dict) else {}

    raw_total = safetensors.get("total")
    if not isinstance(raw_total, (int, float)) or isinstance(raw_total, bool):
        raw_total = gguf.get("total")
    params_b: Optional[float] = None
    if isinstance(raw_total, (int, float)) and not isinstance(raw_total, bool) and raw_total > 0:
        params_b = float(raw_total) / 1e9

    ctx_raw = gguf.get("context_length")
    if ctx_raw is None:
        ctx_raw = config.get("max_position_embeddings")
    context_length: Optional[int] = None
    if isinstance(ctx_raw, (int, float)) and not isinstance(ctx_raw, bool) and ctx_raw > 0:
        context_length = int(ctx_raw)

    architecture: Optional[str] = None
    if isinstance(gguf.get("architecture"), str) and gguf["architecture"].strip():
        architecture = gguf["architecture"].strip()
    elif isinstance(config.get("architectures"), list) and config["architectures"]:
        first_arch = config["architectures"][0]
        if isinstance(first_arch, str) and first_arch.strip():
            architecture = first_arch.strip()

    resolved_id = str(data.get("id") or model_id).strip()
    return {
        "model_id": resolved_id,
        "params_b": params_b,
        "active_params_b": params_b,
        "context_length": context_length,
        "architecture": architecture,
        "estimated_vram_gb": _compute_estimated_vram_gb(params_b),
        "domain_scores": {},
        "primary_domain_key": "",
        "source": "hf_online",
    }


def _fetch_hf_online(model_id: str, timeout: float) -> Optional[Dict[str, Any]]:
    encoded = urllib.parse.quote(model_id.strip(), safe="/")
    url = f"{HF_MODELS_API_BASE}{encoded}"
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "benchwarmer-metadata-proxy/1.0", "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
        body = raw.decode("utf-8", errors="replace") if isinstance(raw, (bytes, bytearray)) else str(raw)
        data = json.loads(body)
    except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    return _extract_hf_metadata(model_id, data)


def resolve_model_metadata(
    bw: "BenchWarmer",
    model_id: str,
    *,
    allow_online: bool = False,
    timeout: float = 5.0,
    ttl_seconds: float = DEFAULT_TTL_SECONDS,
) -> Optional[Dict[str, Any]]:
    """Resolve model metadata across benchmarks.db -> local SQLite proxy cache -> optional HF API."""
    if not model_id or not model_id.strip():
        return None

    clean_id = model_id.strip()

    # 1. Local BenchWarmer benchmarks.db
    rec = bw.get_model(clean_id)
    if rec is not None:
        return {
            "model_id": rec.model_id,
            "params_b": rec.params_b,
            "active_params_b": rec.active_params_b,
            "context_length": rec.context_length,
            "architecture": rec.architecture,
            "estimated_vram_gb": dict(rec.estimated_vram_gb),
            "domain_scores": dict(rec.domain_scores),
            "primary_domain_key": rec.primary_domain_key,
            "source": "benchmarks_db",
        }

    # 2. Local SQLite proxy cache
    cached = _read_cache(clean_id, ttl_seconds=ttl_seconds)
    if cached is not None:
        return cached

    # 3. Optional online Hugging Face Hub lookup
    if not allow_online:
        return None

    online = _fetch_hf_online(clean_id, timeout=timeout)
    if online is None:
        return None

    _write_cache(clean_id, online)
    if online["model_id"].lower() != clean_id.lower():
        _write_cache(online["model_id"], online)
    return online
