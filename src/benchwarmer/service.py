"""Transport-blind BenchWarmer Oracle service class (zero external dependencies).

Hosted by the environment's proxy worker via ``pythonConfig.serviceClass``
(``benchwarmer.service:BenchWarmerService``). Contains zero ``auragrid`` imports
and zero IPC/HTTP transport code.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from benchwarmer.api import BenchWarmer


class BenchWarmerService:
    """Plain Python service exposing BenchWarmer Oracle methods."""

    def __init__(
        self,
        *,
        db_path: Optional[str] = None,
        bw: Optional[BenchWarmer] = None,
        host: Any = None,
    ) -> None:
        self._host = host
        self._owns_bw = bw is None
        self._bw = bw if bw is not None else BenchWarmer(db_path=db_path)

    def close(self) -> None:
        """Close backing BenchWarmer instance if owned by this service."""
        if self._owns_bw:
            self._bw.close()

    def health(self) -> Dict[str, Any]:
        """Return service health, DB version/checksum, and model count."""
        meta = self._bw.get_metadata()
        model_count_raw = meta.get("model_count", "0")
        try:
            model_count = int(model_count_raw)
        except (TypeError, ValueError):
            model_count = 0
        return {
            "status": "ok",
            "db_version": meta.get("version", ""),
            "db_checksum": meta.get("canonical_sha256", ""),
            "model_count": model_count,
        }

    def get_model(self, model_id: str) -> Optional[Dict[str, Any]]:
        """Fetch complete benchmark record for a model."""
        rec = self._bw.get_model(model_id)
        return rec.to_dict() if rec is not None else None

    def resolve_metadata(self, model_id: str, allow_online: bool = False) -> Optional[Dict[str, Any]]:
        """Resolve model metadata offline-first with optional HF online fallback."""
        return self._bw.resolve_metadata(model_id, allow_online=allow_online)

    def rank(
        self,
        benchmark: str = "hf_v2_avg",
        limit: int = 10,
        max_vram_gb: Optional[float] = None,
        quant: str = "q4_k_m",
        domain: Optional[str] = None,
        exclude_contaminated: bool = True,
    ) -> List[Dict[str, Any]]:
        """Rank models by benchmark or domain with VRAM and contamination filters."""
        rows = self._bw.rank(
            benchmark=benchmark,
            limit=limit,
            max_vram_gb=max_vram_gb,
            quant=quant,
            domain=domain,
            exclude_contaminated=exclude_contaminated,
        )
        return [r.to_dict() for r in rows]

    def pareto_frontier(
        self,
        metric: str = "hf_v2_avg",
        max_vram_gb: Optional[float] = None,
        quant: str = "q4_k_m",
        domain: Optional[str] = None,
        exclude_contaminated: bool = True,
    ) -> List[Dict[str, Any]]:
        """Compute Pareto frontier of capability score vs VRAM footprint."""
        points = self._bw.pareto_frontier(
            metric=metric,
            max_vram_gb=max_vram_gb,
            quant=quant,
            domain=domain,
            exclude_contaminated=exclude_contaminated,
        )
        return [p.to_dict() for p in points]

    def score_candidates(
        self,
        candidates: List[str],
        weights: Dict[str, float],
        strict_benchmarks: bool = False,
    ) -> List[Dict[str, Any]]:
        """Score candidate models against weighted benchmark preferences."""
        scored = self._bw.score_candidates(
            candidates=candidates,
            weights=weights,
            strict_benchmarks=strict_benchmarks,
        )
        return [s.to_dict() for s in scored]

    def detect_anomalies(self, model_id: str) -> Dict[str, Any]:
        """Audit a model for benchmark contamination and anomaly signals."""
        return self._bw.detect_anomalies(model_id).to_dict()
