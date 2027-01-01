"""Offline unit tests for multi-feed live upstream ingestion and merging."""

from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT_DIR / "src"))
sys.path.insert(0, str(ROOT_DIR / "scripts"))

import upstream_feeds
from upstream_feeds import (
    ingest_live_feeds,
    lookup_openrouter_meta,
    merge_feed_records,
    parse_livebench_aggregates,
    parse_lmarena_rows,
    parse_openrouter_models,
    parse_swebench_leaderboards,
)


class TestUpstreamFeeds(unittest.TestCase):
    def setUp(self):
        self.cutoff = "2026-01-01"

    def test_01_parse_openrouter_models_and_lookup(self):
        payload = {
            "data": [
                {
                    "id": "acme/super-coder-7b",
                    "hugging_face_id": "acme-ai/Super-Coder-7B",
                    "name": "Acme: Super Coder 7B",
                    "created": 1780272000,  # 2026-06-01T00:00:00Z
                    "context_length": 262144,
                    "is_open_weight": True,
                    "architecture": {"modality": "text->text"},
                }
            ]
        }
        index = parse_openrouter_models(payload)
        meta_by_hf = lookup_openrouter_meta(index, "acme-ai/Super-Coder-7B")
        self.assertIsNotNone(meta_by_hf)
        self.assertEqual(meta_by_hf["context_length"], 262144)
        self.assertEqual(meta_by_hf["release_date"], "2026-06-01")
        self.assertTrue(meta_by_hf["is_open_weight"])

        meta_by_or = lookup_openrouter_meta(index, "acme/super-coder-7b")
        self.assertIsNotNone(meta_by_or)
        self.assertEqual(meta_by_or["openrouter_id"], "acme/super-coder-7b")

    def test_02_parse_swebench_verified_dedup_and_cutoff(self):
        payload = {
            "leaderboards": [
                {
                    "name": "Verified",
                    "results": [
                        {
                            "name": "AgentA + Alpha-1",
                            "model_org": "acme",
                            "model_display": "Alpha-1",
                            "date": "2026-05-01",
                            "model_release_date": "2026-04-15",
                            "resolved": 72.4,
                            "os_model": False,
                            "agent": "AgentA",
                        },
                        {
                            "name": "AgentB + Alpha-1",
                            "model_org": "acme",
                            "model_display": "Alpha-1",
                            "date": "2026-06-01",
                            "model_release_date": "2026-04-15",
                            "resolved": 78.8,
                            "os_model": False,
                            "agent": "AgentB",
                        },
                        {
                            "name": "OldModel",
                            "model_org": "legacy",
                            "model_display": "Old-1",
                            "date": "2025-02-01",
                            "model_release_date": "2025-01-10",
                            "resolved": 40.0,
                            "os_model": True,
                        },
                    ],
                },
                {
                    "name": "Lite",
                    "results": [
                        {
                            "name": "LiteOnly",
                            "model_org": "acme",
                            "model_display": "Lite-1",
                            "date": "2026-06-01",
                            "resolved": 55.0,
                        }
                    ],
                },
            ]
        }
        models = parse_swebench_leaderboards(payload, cutoff_date=self.cutoff, verified_only=True)
        self.assertEqual(len(models), 1)
        self.assertEqual(models[0]["model_id"], "acme/Alpha-1")
        self.assertEqual(models[0]["benchmarks"]["swe_bench_verified"], 78.8)

    def test_03_parse_lmarena_rows_text_and_vision(self):
        text_rows = [
            {
                "model_name": "Alpha 1",
                "organization": "Acme",
                "license": "Proprietary",
                "rating": 1412.345,
                "vote_count": 500,
                "category": "overall",
                "leaderboard_publish_date": "2026-12-28",
            },
            {
                "model_name": "LowVotes",
                "organization": "Acme",
                "license": "Proprietary",
                "rating": 1350.0,
                "vote_count": 50,
                "category": "overall",
                "leaderboard_publish_date": "2026-12-28",
            },
            {
                "model_name": "CodingOnly",
                "organization": "Acme",
                "license": "Proprietary",
                "rating": 1390.0,
                "vote_count": 800,
                "category": "coding",
                "leaderboard_publish_date": "2026-12-28",
            },
        ]
        vision_rows = [
            {
                "model_name": "Alpha 1",
                "organization": "Acme",
                "license": "Proprietary",
                "rating": 1320.5,
                "vote_count": 300,
                "category": "overall",
                "leaderboard_publish_date": "2026-12-28",
            }
        ]
        models = parse_lmarena_rows(text_rows, vision_rows, cutoff_date=self.cutoff, min_votes=200)
        self.assertEqual(len(models), 1)
        self.assertEqual(models[0]["benchmarks"]["arena_elo"], 1412.35)
        self.assertEqual(models[0]["benchmarks"]["vision_arena_elo"], 1320.5)

    def test_04_parse_livebench_aggregates_scaling_and_cutoff(self):
        agg_rows = [
            {"model": "acme/alpha-1", "category": "coding", "avg_score": 0.80, "max_tstamp": 1780272000},
            {"model": "acme/alpha-1", "category": "math", "avg_score": 0.90, "max_tstamp": 1780272000},
            {"model": "old/beta-1", "category": "coding", "avg_score": 0.50, "max_tstamp": 1738872686},
        ]
        models = parse_livebench_aggregates(agg_rows, cutoff_date=self.cutoff)
        self.assertEqual(len(models), 1)
        b = models[0]["benchmarks"]
        self.assertEqual(b["livebench_coding"], 80.0)
        self.assertEqual(b["livebench_math"], 90.0)
        self.assertEqual(b["livebench_avg"], 85.0)

    def test_05_merge_feed_records_and_openrouter_enrichment(self):
        curated = [
            {
                "model_id": "acme/alpha-1",
                "org": "acme",
                "model_name": "alpha-1",
                "context_length": 8192,
                "benchmarks": {"ifeval": 80.0, "arena_elo": 1200.0},
                "raw_metadata": {},
            }
        ]
        lmarena_batch = [
            {
                "model_id": "acme/Alpha-1",
                "org": "acme",
                "model_name": "Alpha-1",
                "context_length": None,
                "benchmarks": {"arena_elo": 1410.0, "vision_arena_elo": 1315.0},
                "raw_metadata": {"source_feed": "lmarena", "upload_date": "2026-12-28"},
            }
        ]
        swebench_batch = [
            {
                "model_id": "acme/Alpha-1",
                "org": "acme",
                "model_name": "Alpha-1",
                "context_length": None,
                "benchmarks": {"swe_bench_verified": 77.5},
                "raw_metadata": {"source_feed": "swebench", "upload_date": "2026-06-01"},
            }
        ]
        aged_non_curated = [
            {
                "model_id": "old/gamma-2",
                "org": "old",
                "model_name": "gamma-2",
                "context_length": None,
                "benchmarks": {"arena_elo": 1180.0},
                "raw_metadata": {"source_feed": "lmarena", "upload_date": "2026-12-01"},
            }
        ]
        or_index = parse_openrouter_models(
            {
                "data": [
                    {
                        "id": "acme/alpha-1",
                        "created": 1780272000,  # 2026-06-01
                        "context_length": 200000,
                        "is_open_weight": False,
                    },
                    {
                        "id": "old/gamma-2",
                        "created": 1704067200,  # 2024-01-01 (aged out)
                        "context_length": 32768,
                        "is_open_weight": True,
                    },
                ]
            }
        )
        merged = merge_feed_records(
            curated_records=curated,
            feed_records_list=[lmarena_batch, swebench_batch, aged_non_curated],
            openrouter_index=or_index,
            cutoff_date=self.cutoff,
        )
        self.assertEqual(len(merged), 1)
        m = merged[0]
        self.assertEqual(m["benchmarks"]["arena_elo"], 1410.0)
        self.assertEqual(m["benchmarks"]["vision_arena_elo"], 1315.0)
        self.assertEqual(m["benchmarks"]["swe_bench_verified"], 77.5)
        self.assertEqual(m["context_length"], 200000)
        self.assertEqual(m["last_modified"], "2026-06-01T00:00:00Z")
        self.assertIn("lmarena", m["raw_metadata"]["sources"])
        self.assertIn("swebench", m["raw_metadata"]["sources"])

    def test_06_ingest_live_feeds_fault_isolation(self):
        policy = {
            "feeds": {
                "openrouter_metadata": {"enabled": True},
                "lmarena": {"enabled": True, "min_votes": 200},
                "swebench": {"enabled": True, "verified_only": True},
                "livebench": {"enabled": True},
            }
        }
        sample_sb = [{"model_id": "acme/alpha-1", "benchmarks": {"swe_bench_verified": 75.0}, "raw_metadata": {"source_feed": "swebench"}}]
        with patch.object(upstream_feeds, "fetch_openrouter_metadata", side_effect=RuntimeError("timeout")), \
             patch.object(upstream_feeds, "fetch_lmarena_models", side_effect=RuntimeError("503")), \
             patch.object(upstream_feeds, "fetch_swebench_models", return_value=sample_sb), \
             patch.object(upstream_feeds, "fetch_livebench_models", return_value=[]):
            batches, or_idx, counts = ingest_live_feeds(policy, cutoff_date=self.cutoff)

        self.assertEqual(or_idx, {})
        self.assertEqual(counts["swebench"], 1)
        self.assertEqual(counts["livebench"], 0)
        self.assertEqual(len(batches), 2)


if __name__ == "__main__":
    unittest.main()
