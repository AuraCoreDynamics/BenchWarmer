"""Unit tests for rolling-window holdings policy, release gating, and version bumping."""

from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT_DIR / "src"))
sys.path.insert(0, str(ROOT_DIR / "scripts"))

from holdings_policy import (
    apply_org_cap,
    bump_patch_version,
    bump_patch_version_string,
    compute_cutoff_date,
    compute_holdings_diff,
    evaluate_hf_row,
    format_release_notes,
    is_within_rolling_window,
    load_policy,
)


def _create_models_db(path: Path, model_ids: list[str]) -> None:
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE models (model_id TEXT PRIMARY KEY)")
    conn.executemany("INSERT INTO models (model_id) VALUES (?)", [(m,) for m in model_ids])
    conn.commit()
    conn.close()


class TestHoldingsPolicy(unittest.TestCase):
    def setUp(self):
        self.policy = load_policy()
        self.cutoff = compute_cutoff_date(365, reference_date="2027-01-01")

    def test_01_compute_cutoff_date_rolling_365(self):
        self.assertEqual(self.cutoff, "2026-01-01")
        with self.assertRaises(ValueError):
            compute_cutoff_date(0, reference_date="2027-01-01")

    def test_02_rolling_window_prefers_upload_date_and_ages_out_old_models(self):
        self.assertTrue(is_within_rolling_window("2026-06-15T00:00:00Z", "2024-01-01", self.cutoff))
        self.assertFalse(is_within_rolling_window("2025-12-31T00:00:00Z", "2026-08-01", self.cutoff))
        self.assertTrue(is_within_rolling_window("", "2026-02-01", self.cutoff))
        self.assertFalse(is_within_rolling_window("", "", self.cutoff))

    def test_03_evaluate_hf_row_tiered_quality_gate(self):
        base = {
            "flagged": False,
            "upload_date": "2026-06-01",
            "sub_date": "2026-06-01",
            "likes": 5,
            "hf_avg": 25.0,
            "type": "fine-tuned on domain-specific datasets",
            "official_provider": False,
        }
        # Low-signal community fine-tune rejected
        self.assertFalse(evaluate_hf_row(base, self.policy, self.cutoff))

        # Flagged always rejected even if official
        flagged = {**base, "flagged": True, "official_provider": True}
        self.assertFalse(evaluate_hf_row(flagged, self.policy, self.cutoff))

        # Aged-out model rejected even if official
        old = {**base, "upload_date": "2025-05-01", "official_provider": True}
        self.assertFalse(evaluate_hf_row(old, self.policy, self.cutoff))

        # Non-official merge/moerge rejected even with high likes
        merge = {**base, "type": "🤝 base merges and moerges", "likes": 500, "hf_avg": 70.0}
        self.assertFalse(evaluate_hf_row(merge, self.policy, self.cutoff))

        # Official provider admitted
        official = {**base, "official_provider": True}
        self.assertTrue(evaluate_hf_row(official, self.policy, self.cutoff))

        # Pretrained requires pretrained_min_likes
        pretrained_low = {**base, "type": "🟢 pretrained", "likes": 3}
        pretrained_ok = {**base, "type": "🟢 pretrained", "likes": 12}
        self.assertFalse(evaluate_hf_row(pretrained_low, self.policy, self.cutoff))
        self.assertTrue(evaluate_hf_row(pretrained_ok, self.policy, self.cutoff))

        # Community requires both likes and hf_avg thresholds
        comm_low_score = {**base, "likes": 80, "hf_avg": 15.0}
        comm_ok = {**base, "likes": 80, "hf_avg": 25.0}
        self.assertFalse(evaluate_hf_row(comm_low_score, self.policy, self.cutoff))
        self.assertTrue(evaluate_hf_row(comm_ok, self.policy, self.cutoff))

    def test_04_apply_org_cap(self):
        models = [
            {"org": "acme", "model_id": f"acme/m{i}"} for i in range(5)
        ] + [{"org": "other", "model_id": "other/m0"}]
        capped = apply_org_cap(models, 2)
        self.assertEqual([m["model_id"] for m in capped], ["acme/m0", "acme/m1", "other/m0"])

    def test_05_compute_holdings_diff_gates_release_on_new_models_only(self):
        with tempfile.TemporaryDirectory() as td:
            old_db = Path(td) / "old.db"
            aged_out_db = Path(td) / "aged.db"
            new_model_db = Path(td) / "new.db"

            _create_models_db(old_db, ["org/a", "org/b"])
            _create_models_db(aged_out_db, ["org/a"])
            _create_models_db(new_model_db, ["org/a", "org/c"])

            # Aging out alone must NOT trigger a release
            diff_aged = compute_holdings_diff(old_db, aged_out_db)
            self.assertFalse(diff_aged["should_release"])
            self.assertEqual(diff_aged["added_count"], 0)
            self.assertEqual(diff_aged["removed_ids"], ["org/b"])

            # Adding a new model triggers a release (and folds in aged-out removals)
            diff_new = compute_holdings_diff(old_db, new_model_db)
            self.assertTrue(diff_new["should_release"])
            self.assertEqual(diff_new["added_ids"], ["org/c"])
            self.assertEqual(diff_new["removed_ids"], ["org/b"])

            notes = format_release_notes(diff_new, "0.1.3", cutoff_date=self.cutoff)
            self.assertIn("v0.1.3", notes)
            self.assertIn("org/c", notes)
            self.assertIn("org/b", notes)

    def test_06_bump_patch_version_updates_all_manifests(self):
        self.assertEqual(bump_patch_version_string("0.1.2"), "0.1.3")
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "src" / "benchwarmer").mkdir(parents=True)
            (root / "recipe").mkdir(parents=True)

            (root / "pyproject.toml").write_text('[project]\nversion = "0.1.2"\n', encoding="utf-8")
            (root / "src" / "benchwarmer" / "__init__.py").write_text('__version__ = "0.1.2"\n', encoding="utf-8")
            (root / "recipe" / "meta.yaml").write_text('{% set version = "0.1.2" %}\n', encoding="utf-8")

            old_v, new_v = bump_patch_version(root)
            self.assertEqual((old_v, new_v), ("0.1.2", "0.1.3"))
            self.assertIn('version = "0.1.3"', (root / "pyproject.toml").read_text(encoding="utf-8"))
            self.assertIn('__version__ = "0.1.3"', (root / "src" / "benchwarmer" / "__init__.py").read_text(encoding="utf-8"))
            self.assertIn('{% set version = "0.1.3" %}', (root / "recipe" / "meta.yaml").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
