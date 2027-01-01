#!/usr/bin/env python3
"""Multi-feed live upstream ingestion for BenchWarmer.

Supports independently toggleable live feeds configured in holdings_policy.json:
- LMArena (Chatbot Arena) text + vision Elo leaderboards
- SWE-bench Verified leaderboard (GitHub raw JSON)
- LiveBench contamination-free multi-category leaderboard (HF Parquet via DuckDB)
- OpenRouter Public Models API (lightweight metadata enricher: context_length, release_date, open-weight flag)

Pure Python stdlib for JSON/HTTP feeds; optional DuckDB for Parquet feeds with
graceful degradation so a single upstream failure never blocks the build.
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sys
from typing import Any, Callable, Dict, List, Optional, Tuple
import urllib.parse
import urllib.request

from holdings_policy import is_within_rolling_window

OPENROUTER_MODELS_URL = "https://openrouter.ai/api/v1/models"
SWEBENCH_LEADERBOARDS_URL = (
    "https://raw.githubusercontent.com/SWE-bench/swe-bench.github.io/master/data/leaderboards.json"
)
LMARENA_PARQUET_API_URL = (
    "https://huggingface.co/api/datasets/lmarena-ai/leaderboard-dataset/parquet"
)
LMARENA_FILTER_API_URL = "https://datasets-server.huggingface.co/filter"
LIVEBENCH_PARQUET_API_URL = (
    "https://huggingface.co/api/datasets/livebench/model_judgment/parquet"
)

USER_AGENT = "BenchWarmer/0.1 (+https://github.com/benchwarmer)"

LIVEBENCH_CATEGORY_MAP = {
    "coding": "livebench_coding",
    "reasoning": "livebench_reasoning",
    "math": "livebench_math",
    "data_analysis": "livebench_data_analysis",
    "instruction_following": "livebench_if",
    "IF": "livebench_if",
    "language": "livebench_language",
}


def _http_get_json(url: str, timeout: int = 20) -> Any:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _http_download_file(url: str, dest: Path, timeout: int = 60) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        dest.write_bytes(resp.read())
    return dest


def normalize_slug(text: str) -> str:
    """Normalize org/model identifiers for cross-feed matching."""
    return re.sub(r"[^a-z0-9]+", "", (text or "").lower())


def _canonical_org(org: Optional[str]) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9._-]+", "-", (org or "").strip()).strip("-").lower()
    return cleaned or "community"


def _canonical_model_slug(name: str) -> str:
    cleaned = re.sub(r"\s+", "-", (name or "").strip())
    cleaned = re.sub(r"[^a-zA-Z0-9._-]+", "-", cleaned).strip("-")
    return cleaned


def _epoch_to_iso_date(ts: Any) -> Optional[str]:
    if ts is None:
        return None
    try:
        val = float(ts)
        if val <= 0:
            return None
        return datetime.fromtimestamp(val, tz=timezone.utc).date().isoformat()
    except (TypeError, ValueError, OSError):
        return None


def _parse_params_from_name(name: str) -> Optional[float]:
    m = re.search(r"(\d+(?:\.\d+)?)[bB]\b", name or "")
    if m:
        try:
            val = float(m.group(1))
            return round(val, 2) if val > 0 else None
        except ValueError:
            return None
    return None


# ---------------------------------------------------------------------------
# 1. OpenRouter Metadata Enricher
# ---------------------------------------------------------------------------

def parse_openrouter_models(payload: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """Build lookup index from OpenRouter /api/v1/models payload."""
    index: Dict[str, Dict[str, Any]] = {}
    items = payload.get("data") if isinstance(payload, dict) else []
    if not isinstance(items, list):
        return index

    for item in items:
        if not isinstance(item, dict):
            continue
        or_id = str(item.get("id") or "").strip()
        if not or_id:
            continue
        hf_id = str(item.get("hugging_face_id") or "").strip()
        created_date = _epoch_to_iso_date(item.get("created"))
        ctx = item.get("context_length")
        try:
            context_length = int(ctx) if ctx is not None and int(ctx) > 0 else None
        except (TypeError, ValueError):
            context_length = None

        is_open = bool(item.get("is_open_weight"))
        arch = item.get("architecture") if isinstance(item.get("architecture"), dict) else {}
        meta = {
            "openrouter_id": or_id,
            "hugging_face_id": hf_id or None,
            "context_length": context_length,
            "release_date": created_date,
            "is_open_weight": is_open,
            "modality": arch.get("modality"),
        }

        keys = {
            or_id.lower(),
            normalize_slug(or_id),
        }
        if "/" in or_id:
            keys.add(normalize_slug(or_id.split("/", 1)[1]))
        if hf_id:
            keys.add(hf_id.lower())
            keys.add(normalize_slug(hf_id))
            if "/" in hf_id:
                keys.add(normalize_slug(hf_id.split("/", 1)[1]))
        if item.get("name"):
            keys.add(normalize_slug(str(item["name"])))

        for k in keys:
            if k and k not in index:
                index[k] = meta

    return index


def fetch_openrouter_metadata(
    fetcher: Callable[[str], Any] = _http_get_json,
) -> Dict[str, Dict[str, Any]]:
    payload = fetcher(OPENROUTER_MODELS_URL)
    return parse_openrouter_models(payload)


def lookup_openrouter_meta(
    openrouter_index: Dict[str, Dict[str, Any]],
    model_id: str,
    model_name: str = "",
) -> Optional[Dict[str, Any]]:
    if not openrouter_index:
        return None
    candidates = [
        model_id.lower(),
        normalize_slug(model_id),
        normalize_slug(model_name or (model_id.split("/", 1)[-1] if "/" in model_id else model_id)),
    ]
    for key in candidates:
        if key in openrouter_index:
            return openrouter_index[key]
    return None


# ---------------------------------------------------------------------------
# 2. SWE-bench Verified Feed
# ---------------------------------------------------------------------------

def _extract_swebench_model_name(entry: Dict[str, Any]) -> Tuple[str, str]:
    org = _canonical_org(entry.get("model_org"))
    display = str(entry.get("model_display") or "").strip()
    if not display:
        for tag in entry.get("tags") or []:
            if isinstance(tag, str) and tag.lower().startswith("model:"):
                display = tag.split(":", 1)[1].strip()
                break
    if not display:
        display = str(entry.get("name") or "").strip()
    return org, display


def parse_swebench_leaderboards(
    payload: Dict[str, Any],
    cutoff_date: str,
    verified_only: bool = True,
) -> List[Dict[str, Any]]:
    """Parse SWE-bench leaderboards.json, keeping the best resolved score per model."""
    leaderboards = payload.get("leaderboards") if isinstance(payload, dict) else []
    if not isinstance(leaderboards, list):
        return []

    best_by_model: Dict[str, Dict[str, Any]] = {}
    for lb in leaderboards:
        if not isinstance(lb, dict):
            continue
        lb_name = str(lb.get("name") or "").strip().lower()
        if verified_only and lb_name != "verified":
            continue
        if lb_name not in {"verified", "lite", "multimodal"}:
            continue

        bench_key = "swe_bench_verified" if lb_name == "verified" else f"swe_bench_{lb_name}"
        for entry in lb.get("results") or []:
            if not isinstance(entry, dict):
                continue
            resolved = entry.get("resolved")
            if resolved is None:
                continue
            try:
                score = float(resolved)
            except (TypeError, ValueError):
                continue

            eval_date = str(entry.get("date") or "").strip()[:10]
            rel_date = str(entry.get("model_release_date") or "").strip()[:10]
            if not is_within_rolling_window(rel_date or eval_date, eval_date, cutoff_date):
                continue

            org, display = _extract_swebench_model_name(entry)
            if not display:
                continue
            slug = _canonical_model_slug(display)
            model_id = f"{org}/{slug}" if "/" not in display else display
            key = normalize_slug(model_id)

            existing = best_by_model.get(key)
            if existing is None or score > existing["benchmarks"].get(bench_key, -1.0):
                is_open = bool(entry.get("os_model"))
                params_b = _parse_params_from_name(display)
                best_by_model[key] = {
                    "model_id": model_id,
                    "org": model_id.split("/", 1)[0],
                    "model_name": model_id.split("/", 1)[-1],
                    "base_model": None,
                    "params_b": params_b,
                    "active_params_b": params_b,
                    "context_length": None,
                    "architecture": "Transformer" if is_open else "Proprietary",
                    "license": "open-weights" if is_open else "proprietary",
                    "precision": "BF16" if is_open else "Unknown",
                    "is_moe": 0,
                    "benchmarks": {bench_key: round(score, 2)},
                    "raw_metadata": {
                        "source_feed": "swebench",
                        "upload_date": rel_date or eval_date,
                        "sub_date": eval_date,
                        "swebench_agent": entry.get("agent"),
                        "os_model": is_open,
                    },
                }

    return list(best_by_model.values())


def fetch_swebench_models(
    cutoff_date: str,
    verified_only: bool = True,
    fetcher: Callable[[str], Any] = _http_get_json,
) -> List[Dict[str, Any]]:
    payload = fetcher(SWEBENCH_LEADERBOARDS_URL)
    return parse_swebench_leaderboards(payload, cutoff_date=cutoff_date, verified_only=verified_only)


# ---------------------------------------------------------------------------
# 3. LMArena (Chatbot Arena) Feed
# ---------------------------------------------------------------------------

def parse_lmarena_rows(
    text_rows: List[Dict[str, Any]],
    vision_rows: Optional[List[Dict[str, Any]]] = None,
    cutoff_date: str = "2025-01-01",
    min_votes: int = 200,
) -> List[Dict[str, Any]]:
    """Parse LMArena text + vision leaderboard rows into BenchWarmer records."""
    by_key: Dict[str, Dict[str, Any]] = {}

    def _ingest_rows(rows: List[Dict[str, Any]], bench_key: str) -> None:
        for r in rows:
            if not isinstance(r, dict):
                continue
            if str(r.get("category") or "").strip().lower() != "overall":
                continue
            votes = r.get("vote_count") or 0
            try:
                if float(votes) < float(min_votes):
                    continue
            except (TypeError, ValueError):
                continue

            pub_date = str(r.get("leaderboard_publish_date") or "").strip()[:10]
            if pub_date and not is_within_rolling_window(pub_date, pub_date, cutoff_date):
                continue

            rating = r.get("rating")
            if rating is None:
                continue
            try:
                elo = round(float(rating), 2)
            except (TypeError, ValueError):
                continue

            raw_name = str(r.get("model_name") or "").strip()
            if not raw_name:
                continue
            org = _canonical_org(r.get("organization"))
            slug = _canonical_model_slug(raw_name)
            model_id = f"{org}/{slug}" if "/" not in raw_name else raw_name
            key = normalize_slug(model_id)

            lic = str(r.get("license") or "other").strip()
            is_prop = lic.lower() == "proprietary"
            params_b = None if is_prop else _parse_params_from_name(raw_name)

            rec = by_key.get(key)
            if rec is None:
                rec = {
                    "model_id": model_id,
                    "org": org,
                    "model_name": slug,
                    "base_model": None,
                    "params_b": params_b,
                    "active_params_b": params_b,
                    "context_length": None,
                    "architecture": "Proprietary" if is_prop else "Transformer",
                    "license": "proprietary" if is_prop else lic,
                    "precision": "Unknown" if is_prop else "BF16",
                    "is_moe": 0,
                    "benchmarks": {},
                    "raw_metadata": {
                        "source_feed": "lmarena",
                        "upload_date": pub_date,
                        "sub_date": pub_date,
                        "lmarena_votes": int(float(votes)),
                        "lmarena_display_name": raw_name,
                    },
                }
                by_key[key] = rec

            rec["benchmarks"][bench_key] = elo
            if pub_date and pub_date > str(rec["raw_metadata"].get("upload_date") or ""):
                rec["raw_metadata"]["upload_date"] = pub_date

    _ingest_rows(text_rows or [], "arena_elo")
    _ingest_rows(vision_rows or [], "vision_arena_elo")
    return list(by_key.values())


def _fetch_lmarena_config_rows(
    config: str,
    parquet_meta: Dict[str, Any],
    cache_dir: Optional[Path],
    refresh: bool,
) -> List[Dict[str, Any]]:
    urls = (parquet_meta.get(config) or {}).get("latest") or []
    try:
        import duckdb  # type: ignore

        if urls:
            local_pq = (cache_dir / f"lmarena_{config}_latest.parquet") if cache_dir else None
            target = urls[0]
            if local_pq is not None:
                if refresh or not local_pq.exists():
                    _http_download_file(urls[0], local_pq)
                target = local_pq.as_posix()
            con = duckdb.connect()
            q = (
                f"SELECT model_name, organization, license, rating, vote_count, category, "
                f"leaderboard_publish_date FROM '{target}' WHERE category = 'overall'"
            )
            rows = con.execute(q).fetchall()
            cols = [c[0] for c in con.execute(q).description]
            con.close()
            return [dict(zip(cols, r)) for r in rows]
    except Exception:
        pass

    # Pure-stdlib fallback via HF datasets-server filter endpoint (paginated)
    results: List[Dict[str, Any]] = []
    offset = 0
    page_size = 100
    while offset < 1000:
        params = urllib.parse.urlencode(
            {
                "dataset": "lmarena-ai/leaderboard-dataset",
                "config": config,
                "split": "latest",
                "where": "\"category\"='overall'",
                "offset": offset,
                "length": page_size,
            }
        )
        data = _http_get_json(f"{LMARENA_FILTER_API_URL}?{params}")
        batch = [item.get("row", {}) for item in data.get("rows") or []]
        if not batch:
            break
        results.extend(batch)
        if len(batch) < page_size:
            break
        offset += page_size
    return results


def fetch_lmarena_models(
    cutoff_date: str,
    min_votes: int = 200,
    cache_dir: Optional[Path] = None,
    refresh: bool = False,
) -> List[Dict[str, Any]]:
    parquet_meta = _http_get_json(LMARENA_PARQUET_API_URL)
    text_rows = _fetch_lmarena_config_rows("text", parquet_meta, cache_dir, refresh)
    vision_rows = _fetch_lmarena_config_rows("vision", parquet_meta, cache_dir, refresh)
    return parse_lmarena_rows(
        text_rows=text_rows,
        vision_rows=vision_rows,
        cutoff_date=cutoff_date,
        min_votes=min_votes,
    )


# ---------------------------------------------------------------------------
# 4. LiveBench Feed
# ---------------------------------------------------------------------------

def parse_livebench_aggregates(
    agg_rows: List[Dict[str, Any]],
    cutoff_date: str,
) -> List[Dict[str, Any]]:
    """Convert per-(model, category) LiveBench aggregate rows into BenchWarmer records."""
    by_model: Dict[str, Dict[str, Any]] = {}
    for r in agg_rows:
        if not isinstance(r, dict):
            continue
        raw_model = str(r.get("model") or "").strip()
        if not raw_model:
            continue
        cat_raw = str(r.get("category") or "").strip()
        bench_key = LIVEBENCH_CATEGORY_MAP.get(cat_raw) or LIVEBENCH_CATEGORY_MAP.get(cat_raw.lower())
        if not bench_key:
            continue
        avg_score = r.get("avg_score")
        if avg_score is None:
            continue
        try:
            fval = float(avg_score)
        except (TypeError, ValueError):
            continue
        # LiveBench scores are 0.0-1.0; scale to 0.0-100.0
        scaled = round(fval * 100.0 if 0.0 <= fval <= 1.0 else fval, 2)
        eval_date = _epoch_to_iso_date(r.get("max_tstamp")) or ""

        rec = by_model.setdefault(
            raw_model,
            {
                "raw_model": raw_model,
                "benchmarks": {},
                "eval_date": eval_date,
            },
        )
        rec["benchmarks"][bench_key] = scaled
        if eval_date and eval_date > rec["eval_date"]:
            rec["eval_date"] = eval_date

    records: List[Dict[str, Any]] = []
    for raw_model, info in by_model.items():
        eval_date = info["eval_date"]
        if eval_date and not is_within_rolling_window(eval_date, eval_date, cutoff_date):
            continue
        benches = info["benchmarks"]
        if not benches:
            continue
        benches["livebench_avg"] = round(sum(benches.values()) / len(benches), 2)

        if "/" in raw_model:
            org, model_name = raw_model.split("/", 1)
        else:
            org = "livebench"
            model_name = raw_model
        org = _canonical_org(org)
        slug = _canonical_model_slug(model_name)
        model_id = f"{org}/{slug}"
        params_b = _parse_params_from_name(model_name)

        records.append(
            {
                "model_id": model_id,
                "org": org,
                "model_name": slug,
                "base_model": None,
                "params_b": params_b,
                "active_params_b": params_b,
                "context_length": None,
                "architecture": "Transformer" if params_b else "Proprietary",
                "license": "other" if params_b else "proprietary",
                "precision": "BF16" if params_b else "Unknown",
                "is_moe": 0,
                "benchmarks": benches,
                "raw_metadata": {
                    "source_feed": "livebench",
                    "upload_date": eval_date,
                    "sub_date": eval_date,
                    "livebench_model": raw_model,
                },
            }
        )
    return records


def fetch_livebench_models(
    cutoff_date: str,
    cache_dir: Optional[Path] = None,
    refresh: bool = False,
) -> List[Dict[str, Any]]:
    try:
        import duckdb  # type: ignore
    except ImportError:
        print("Warning: duckdb not installed, skipping LiveBench parquet ingestion.", file=sys.stderr)
        return []

    parquet_meta = _http_get_json(LIVEBENCH_PARQUET_API_URL)
    urls = (parquet_meta.get("default") or {}).get("leaderboard") or []
    if not urls:
        return []

    local_pq = (cache_dir / "livebench_leaderboard.parquet") if cache_dir else None
    target = urls[0]
    if local_pq is not None:
        if refresh or not local_pq.exists():
            _http_download_file(urls[0], local_pq)
        target = local_pq.as_posix()

    con = duckdb.connect()
    q = f"""
    SELECT
        model,
        category,
        AVG(score) AS avg_score,
        MAX(tstamp) AS max_tstamp
    FROM '{target}'
    WHERE score IS NOT NULL
    GROUP BY model, category
    """
    rows = con.execute(q).fetchall()
    cols = [c[0] for c in con.execute(q).description]
    con.close()
    agg_rows = [dict(zip(cols, r)) for r in rows]
    return parse_livebench_aggregates(agg_rows, cutoff_date=cutoff_date)


# ---------------------------------------------------------------------------
# 5. Cross-Feed Merge & OpenRouter Enrichment
# ---------------------------------------------------------------------------

def merge_feed_records(
    curated_records: List[Dict[str, Any]],
    feed_records_list: List[List[Dict[str, Any]]],
    openrouter_index: Optional[Dict[str, Dict[str, Any]]] = None,
    cutoff_date: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Merge curated + multi-feed records onto canonical model_ids and enrich from OpenRouter."""
    openrouter_index = openrouter_index or {}
    merged: List[Dict[str, Any]] = []
    by_exact_id: Dict[str, Dict[str, Any]] = {}
    by_norm_key: Dict[str, Dict[str, Any]] = {}
    by_name_slug: Dict[str, Dict[str, Any]] = {}

    def _register(rec: Dict[str, Any]) -> None:
        mid = rec["model_id"]
        by_exact_id[mid.lower()] = rec
        by_norm_key[normalize_slug(mid)] = rec
        name_slug = normalize_slug(rec.get("model_name") or mid.split("/", 1)[-1])
        if name_slug and name_slug not in by_name_slug:
            by_name_slug[name_slug] = rec

    for item in curated_records:
        copy = {
            **item,
            "benchmarks": dict(item.get("benchmarks") or {}),
            "raw_metadata": dict(item.get("raw_metadata") or {}),
        }
        copy["raw_metadata"].setdefault("sources", ["curated"])
        merged.append(copy)
        _register(copy)

    for feed_records in feed_records_list:
        for item in feed_records:
            mid = str(item.get("model_id") or "").strip()
            if not mid:
                continue
            mname = str(item.get("model_name") or mid.split("/", 1)[-1])
            or_meta = lookup_openrouter_meta(openrouter_index, mid, mname)

            # Prefer OpenRouter's canonical org/id when the feed only had a synthetic org
            if or_meta and item.get("org") in {"livebench", "community"}:
                or_id = or_meta["openrouter_id"]
                mid = or_id
                item = {
                    **item,
                    "model_id": or_id,
                    "org": or_id.split("/", 1)[0],
                    "model_name": or_id.split("/", 1)[-1],
                }

            target = (
                by_exact_id.get(mid.lower())
                or by_norm_key.get(normalize_slug(mid))
                or by_name_slug.get(normalize_slug(mname))
            )

            source_name = (item.get("raw_metadata") or {}).get("source_feed", "upstream")
            if target is not None:
                # Merge new benchmarks (live arena_elo overrides synthetic/older arena_elo)
                for b_key, b_val in (item.get("benchmarks") or {}).items():
                    if b_val is None:
                        continue
                    if b_key not in target["benchmarks"] or source_name in {"lmarena", "swebench", "livebench"}:
                        target["benchmarks"][b_key] = b_val
                sources = target["raw_metadata"].setdefault("sources", [])
                if source_name not in sources:
                    sources.append(source_name)
                if not target.get("context_length") and item.get("context_length"):
                    target["context_length"] = item["context_length"]
                if not target.get("params_b") and item.get("params_b"):
                    target["params_b"] = item["params_b"]
                    target["active_params_b"] = item.get("active_params_b") or item["params_b"]
            else:
                copy = {
                    **item,
                    "benchmarks": dict(item.get("benchmarks") or {}),
                    "raw_metadata": dict(item.get("raw_metadata") or {}),
                }
                copy["raw_metadata"].setdefault("sources", [source_name])
                merged.append(copy)
                _register(copy)

    # Enrich all records with OpenRouter metadata (real context length + release date)
    final_records: List[Dict[str, Any]] = []
    for rec in merged:
        is_curated = "curated" in (rec.get("raw_metadata", {}).get("sources") or [])
        or_meta = lookup_openrouter_meta(openrouter_index, rec["model_id"], rec.get("model_name", ""))
        if or_meta:
            if or_meta.get("context_length"):
                rec["context_length"] = or_meta["context_length"]
            if or_meta.get("release_date"):
                rec["raw_metadata"]["release_date"] = or_meta["release_date"]
                rec["last_modified"] = f"{or_meta['release_date']}T00:00:00Z"
            if or_meta.get("openrouter_id"):
                rec["raw_metadata"]["openrouter_id"] = or_meta["openrouter_id"]

        # Enforce rolling 365-day window on non-curated models when OpenRouter gave an older release_date
        if not is_curated and cutoff_date:
            rel = rec["raw_metadata"].get("release_date")
            up = rec["raw_metadata"].get("upload_date")
            sub = rec["raw_metadata"].get("sub_date")
            eff_date = rel or up or sub
            if eff_date and not is_within_rolling_window(eff_date, eff_date, cutoff_date):
                continue

        final_records.append(rec)

    return final_records


def ingest_live_feeds(
    policy: Dict[str, Any],
    cutoff_date: str,
    cache_dir: Optional[Path] = None,
    refresh: bool = False,
) -> Tuple[List[List[Dict[str, Any]]], Dict[str, Dict[str, Any]], Dict[str, int]]:
    """Run all enabled live feeds with fault isolation per feed."""
    feeds_cfg = policy.get("feeds") or {}
    feed_batches: List[List[Dict[str, Any]]] = []
    openrouter_index: Dict[str, Dict[str, Any]] = {}
    counts: Dict[str, int] = {}

    if (feeds_cfg.get("openrouter_metadata") or {}).get("enabled", True):
        try:
            openrouter_index = fetch_openrouter_metadata()
            counts["openrouter_metadata"] = len(openrouter_index)
            print(f"OpenRouter metadata enricher loaded ({len(openrouter_index)} lookup keys).")
        except Exception as exc:
            print(f"Warning: OpenRouter metadata feed failed: {exc}", file=sys.stderr)

    if (feeds_cfg.get("lmarena") or {}).get("enabled", True):
        try:
            min_votes = int((feeds_cfg.get("lmarena") or {}).get("min_votes", 200))
            lma = fetch_lmarena_models(
                cutoff_date=cutoff_date,
                min_votes=min_votes,
                cache_dir=cache_dir,
                refresh=refresh,
            )
            feed_batches.append(lma)
            counts["lmarena"] = len(lma)
            print(f"LMArena feed ingested {len(lma)} models (cutoff >= {cutoff_date}, min_votes >= {min_votes}).")
        except Exception as exc:
            print(f"Warning: LMArena feed failed: {exc}", file=sys.stderr)

    if (feeds_cfg.get("swebench") or {}).get("enabled", True):
        try:
            verified_only = bool((feeds_cfg.get("swebench") or {}).get("verified_only", True))
            sb = fetch_swebench_models(cutoff_date=cutoff_date, verified_only=verified_only)
            feed_batches.append(sb)
            counts["swebench"] = len(sb)
            print(f"SWE-bench feed ingested {len(sb)} models (cutoff >= {cutoff_date}).")
        except Exception as exc:
            print(f"Warning: SWE-bench feed failed: {exc}", file=sys.stderr)

    if (feeds_cfg.get("livebench") or {}).get("enabled", True):
        try:
            lb = fetch_livebench_models(
                cutoff_date=cutoff_date,
                cache_dir=cache_dir,
                refresh=refresh,
            )
            feed_batches.append(lb)
            counts["livebench"] = len(lb)
            print(f"LiveBench feed ingested {len(lb)} models (cutoff >= {cutoff_date}).")
        except Exception as exc:
            print(f"Warning: LiveBench feed failed: {exc}", file=sys.stderr)

    return feed_batches, openrouter_index, counts
