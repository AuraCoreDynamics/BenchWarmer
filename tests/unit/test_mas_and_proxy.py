"""Unit tests for domain/contamination filtering, metadata_proxy, service, and app.manifest.json."""

from __future__ import annotations

import io
import json
import os
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT_DIR / "src"))

from benchwarmer.api import BenchWarmer
from benchwarmer.cli import main as cli_main
from benchwarmer.contracts import QUANT_BITS_MAP
from benchwarmer.service import BenchWarmerService
from benchwarmer.metadata_proxy import resolve_model_metadata


class _FakeHttpResponse:
    def __init__(self, payload: dict) -> None:
        self._raw = json.dumps(payload).encode("utf-8")

    def read(self) -> bytes:
        return self._raw

    def __enter__(self) -> "_FakeHttpResponse":
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        return None


class TestDomainContaminationMetadataAndMas(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.bw = BenchWarmer()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.bw.close()

    def test_rank_and_pareto_domain_and_contamination_filtering(self) -> None:
        # Unfiltered coding ranking should return requested limit
        unfiltered = self.bw.rank(domain="coding", limit=15, exclude_contaminated=False)
        self.assertEqual(len(unfiltered), 15)

        # Filtered ranking must exclude every non-CLEAN model
        filtered = self.bw.rank(domain="coding", limit=10, exclude_contaminated=True)
        self.assertGreater(len(filtered), 0)
        for item in filtered:
            rep = self.bw.detect_anomalies(item.model_id)
            self.assertEqual(rep.status, "CLEAN", f"Expected CLEAN model, got {item.model_id}: {rep.status}")

        # Verify reasoning/math alias works
        reasoning_top = self.bw.rank(domain="reasoning", limit=3, exclude_contaminated=True)
        self.assertEqual(len(reasoning_top), 3)

        # Verify pareto_frontier domain + contamination filtering
        frontier = self.bw.pareto_frontier(
            max_vram_gb=24.0,
            quant="q4_k_m",
            domain="coding",
            exclude_contaminated=True,
        )
        self.assertGreater(len(frontier), 0)
        for pt in frontier:
            self.assertEqual(pt.metric, "domain:coding")
            self.assertLessEqual(pt.estimated_vram_gb, 24.0)
            self.assertEqual(self.bw.detect_anomalies(pt.model_id).status, "CLEAN")

        # Verify CLI --domain and --exclude-contaminated wiring for rank and pareto
        buf = io.StringIO()
        old_stdout = sys.stdout
        sys.stdout = buf
        try:
            rc_rank = cli_main([
                "rank", "--domain", "coding", "--exclude-contaminated", "--limit", "3", "--format", "json"
            ])
        finally:
            sys.stdout = old_stdout
        self.assertEqual(rc_rank, 0)
        cli_rows = json.loads(buf.getvalue())
        self.assertEqual(len(cli_rows), 3)
        for row in cli_rows:
            self.assertEqual(self.bw.detect_anomalies(row["model_id"]).status, "CLEAN")

        buf_p = io.StringIO()
        sys.stdout = buf_p
        try:
            rc_p = cli_main([
                "pareto", "--domain", "coding", "--exclude-contaminated", "--vram", "16", "--quant", "q4_k_m", "--format", "json"
            ])
        finally:
            sys.stdout = old_stdout
        self.assertEqual(rc_p, 0)
        cli_pts = json.loads(buf_p.getvalue())
        self.assertGreater(len(cli_pts), 0)
        self.assertEqual(cli_pts[0]["metric"], "domain:coding")

    def test_metadata_proxy_offline_first_and_sqlite_cache(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            with patch.dict(os.environ, {"BENCHWARMER_CACHE_DIR": tmp_dir}):
                # 1. Local benchmarks.db hit (never hits network)
                with patch("urllib.request.urlopen") as mock_open:
                    db_meta = self.bw.resolve_metadata("microsoft/Phi-4", allow_online=False)
                    mock_open.assert_not_called()
                self.assertIsNotNone(db_meta)
                self.assertEqual(db_meta["source"], "benchmarks_db")
                self.assertEqual(db_meta["model_id"], "microsoft/Phi-4")
                self.assertIn("domain_scores", db_meta)
                self.assertIn("primary_domain_key", db_meta)
                self.assertIn("estimated_vram_gb", db_meta)

                # 2. Missing model with allow_online=False stays strictly offline
                unknown_id = "unseen-org/NewModel-12B-GGUF"
                with patch("urllib.request.urlopen") as mock_open:
                    missing = self.bw.resolve_metadata(unknown_id, allow_online=False)
                    mock_open.assert_not_called()
                self.assertIsNone(missing)

                # 3. allow_online=True parses safetensors.total / gguf fields and caches to SQLite
                hf_payload = {
                    "id": unknown_id,
                    "safetensors": {"total": 12_000_000_000},
                    "gguf": {"architecture": "llama", "context_length": 131072, "total": 12_000_000_000},
                    "config": {"max_position_embeddings": 65536},
                }
                with patch("urllib.request.urlopen", return_value=_FakeHttpResponse(hf_payload)) as mock_open:
                    online_meta = resolve_model_metadata(self.bw, unknown_id, allow_online=True)
                    mock_open.assert_called_once()
                self.assertIsNotNone(online_meta)
                self.assertEqual(online_meta["source"], "hf_online")
                self.assertAlmostEqual(online_meta["params_b"], 12.0, places=6)
                self.assertEqual(online_meta["context_length"], 131072)
                self.assertEqual(online_meta["architecture"], "llama")
                expected_q4 = (12.0 * (QUANT_BITS_MAP["q4_k_m"] / 8.0)) * 1.15
                self.assertAlmostEqual(online_meta["estimated_vram_gb"]["q4_k_m"], expected_q4, places=6)

                # 4. Subsequent offline lookup serves from SQLite proxy cache
                with patch("urllib.request.urlopen") as mock_open:
                    cached_meta = self.bw.resolve_metadata(unknown_id, allow_online=False)
                    mock_open.assert_not_called()
                self.assertIsNotNone(cached_meta)
                self.assertEqual(cached_meta["source"], "proxy_cache")
                self.assertAlmostEqual(cached_meta["params_b"], 12.0, places=6)

                # 5. Network failure gracefully returns None
                with patch(
                    "urllib.request.urlopen",
                    side_effect=urllib.error.URLError("offline"),
                ):
                    err_meta = self.bw.resolve_metadata("missing-org/OfflineModel-7B", allow_online=True)
                self.assertIsNone(err_meta)

    def test_benchwarmer_service_methods_and_json_serializable(self) -> None:
        expected_methods = [
            "health",
            "get_model",
            "resolve_metadata",
            "rank",
            "pareto_frontier",
            "score_candidates",
            "detect_anomalies",
        ]
        for mname in expected_methods:
            fn = getattr(BenchWarmerService, mname, None)
            self.assertTrue(callable(fn), f"Missing callable method {mname}")

        # Verify pure stdlib / zero auragrid imports in service.py
        service_src = (ROOT_DIR / "src" / "benchwarmer" / "service.py").read_text(encoding="utf-8")
        self.assertNotIn("import auragrid", service_src)
        self.assertNotIn("from auragrid", service_src)

        svc = BenchWarmerService(bw=self.bw, host=object())
        health = svc.health()
        self.assertEqual(health["status"], "ok")
        self.assertGreater(health["model_count"], 0)
        self.assertTrue(health["db_version"])
        self.assertTrue(health["db_checksum"])

        payloads = [
            health,
            svc.get_model("microsoft/Phi-4"),
            svc.resolve_metadata("microsoft/Phi-4", allow_online=False),
            svc.rank(benchmark="hf_v2_avg", limit=3, max_vram_gb=24.0, quant="q4_k_m", domain="coding", exclude_contaminated=True),
            svc.pareto_frontier(metric="hf_v2_avg", max_vram_gb=24.0, quant="q4_k_m", domain="coding", exclude_contaminated=True),
            svc.score_candidates(["microsoft/Phi-4", "Qwen/Qwen2.5-72B-Instruct"], {"ifeval": 0.5, "math_hard": 0.5}),
            svc.detect_anomalies("microsoft/Phi-4"),
        ]
        for p in payloads:
            roundtripped = json.loads(json.dumps(p))
            self.assertIsNotNone(roundtripped)

    def test_app_manifest_mas_host_and_auracore_mvenv(self) -> None:
        manifest_path = ROOT_DIR / "app.manifest.json"
        data = json.loads(manifest_path.read_text(encoding="utf-8"))

        svc = data["services"][0]
        self.assertEqual(svc["masId"], "benchwarmer-service")
        self.assertEqual(
            svc["pythonConfig"]["serviceClass"],
            "benchwarmer.service:BenchWarmerService",
        )
        self.assertEqual(svc["pythonConfig"]["managedVenv"], "auracore")
        self.assertNotIn("arguments", svc["pythonConfig"])
        self.assertFalse((ROOT_DIR / "src" / "benchwarmer" / "mas_host.py").exists())

        dist = data["distribution"]
        self.assertEqual(dist["managedVenvName"], "auracore")
        self.assertEqual(dist["compatibleMvenvs"], ["auracore"])

        gui_ep = data["guiEntryPoints"][0]
        self.assertEqual(gui_ep["entryCommand"], "-m benchwarmer.cli gui")


if __name__ == "__main__":
    unittest.main()
