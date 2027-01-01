#!/usr/bin/env python3
"""Holdings policy evaluation, rolling-window filtering, diffing, and version bumping.

Pure Python standard library module used by build_db.py, generate_seed_db.py,
and the nightly_sync.yml GitHub Actions workflow.
"""

from __future__ import annotations

import argparse
from datetime import date, datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
from typing import Any, Dict, List, Optional, Tuple

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_POLICY_PATH = Path(__file__).resolve().parent / "holdings_policy.json"

DEFAULT_POLICY: Dict[str, Any] = {
    "rolling_window_days": 365,
    "drop_flagged": True,
    "exclude_type_substrings": ["merge", "moerge"],
    "tiers": {
        "official_providers": True,
        "pretrained_min_likes": 5,
        "community_min_likes": 25,
        "community_min_hf_avg": 20.0,
    },
    "max_models_per_org": None,
    "min_new_models_for_release": 1,
    "feeds": {
        "lmarena": {"enabled": True, "min_votes": 200},
        "swebench": {"enabled": True, "verified_only": True},
        "livebench": {"enabled": True},
        "openrouter_metadata": {"enabled": True},
        "hf_open_llm_v2": {"enabled": True},
    },
}


def load_policy(policy_path: Optional[Path] = None) -> Dict[str, Any]:
    """Load holdings policy JSON merged with safe defaults."""
    path = Path(policy_path) if policy_path else DEFAULT_POLICY_PATH
    policy = {
        **DEFAULT_POLICY,
        "tiers": dict(DEFAULT_POLICY["tiers"]),
        "exclude_type_substrings": list(DEFAULT_POLICY["exclude_type_substrings"]),
        "feeds": {k: dict(v) for k, v in DEFAULT_POLICY["feeds"].items()},
    }
    if not path.exists():
        return policy

    loaded = json.loads(path.read_text(encoding="utf-8"))
    for key in (
        "rolling_window_days",
        "drop_flagged",
        "exclude_type_substrings",
        "max_models_per_org",
        "min_new_models_for_release",
    ):
        if key in loaded:
            policy[key] = loaded[key]
    if isinstance(loaded.get("tiers"), dict):
        policy["tiers"].update(loaded["tiers"])
    if isinstance(loaded.get("feeds"), dict):
        for feed_name, feed_cfg in loaded["feeds"].items():
            if isinstance(feed_cfg, dict):
                policy["feeds"].setdefault(feed_name, {}).update(feed_cfg)
    return policy


def parse_reference_date(reference_date: Optional[str | date]) -> date:
    """Resolve an optional ISO date string/date to a date object (defaults to UTC today)."""
    if reference_date is None:
        return datetime.now(timezone.utc).date()
    if isinstance(reference_date, datetime):
        return reference_date.date()
    if isinstance(reference_date, date):
        return reference_date
    return date.fromisoformat(str(reference_date).strip()[:10])


def compute_cutoff_date(rolling_window_days: int, reference_date: Optional[str | date] = None) -> str:
    """Compute inclusive YYYY-MM-DD cutoff date for the rolling window."""
    if rolling_window_days <= 0:
        raise ValueError(f"rolling_window_days must be positive, got {rolling_window_days}")
    ref = parse_reference_date(reference_date)
    return (ref - timedelta(days=int(rolling_window_days))).isoformat()


def _extract_model_date(upload_date: Optional[str], sub_date: Optional[str]) -> str:
    """Pick Upload To Hub Date when non-empty, otherwise Submission Date."""
    u = str(upload_date or "").strip()
    if u:
        return u[:10]
    s = str(sub_date or "").strip()
    return s[:10] if s else ""


def is_within_rolling_window(
    upload_date: Optional[str],
    sub_date: Optional[str],
    cutoff_date: str,
) -> bool:
    """Return True iff the model's effective date is on or after cutoff_date."""
    effective = _extract_model_date(upload_date, sub_date)
    if not effective:
        return False
    return effective >= cutoff_date


def _safe_float(value: Any, default: float = 0.0) -> float:
    if value is None:
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _is_truthy(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value or "").strip().lower() in {"1", "true", "yes"}


def evaluate_hf_row(row: Dict[str, Any], policy: Dict[str, Any], cutoff_date: str) -> bool:
    """Evaluate whether a Hugging Face leaderboard row satisfies the holdings policy.

    Expected keys (case-insensitive fallbacks handled):
      flagged, upload_date, sub_date, likes, hf_avg, type, official_provider
    """
    if policy.get("drop_flagged", True) and _is_truthy(row.get("flagged")):
        return False

    if not is_within_rolling_window(row.get("upload_date"), row.get("sub_date"), cutoff_date):
        return False

    model_type = str(row.get("type") or "").lower()
    is_official = _is_truthy(row.get("official_provider"))
    excluded_substrings = [s.lower() for s in policy.get("exclude_type_substrings", [])]

    if not is_official and any(sub in model_type for sub in excluded_substrings):
        return False

    tiers = policy.get("tiers", {})
    if tiers.get("official_providers", True) and is_official:
        return True

    likes = _safe_float(row.get("likes"), 0.0)
    hf_avg = _safe_float(row.get("hf_avg"), 0.0)

    if "pretrained" in model_type and likes >= _safe_float(tiers.get("pretrained_min_likes"), 10.0):
        return True

    if likes >= _safe_float(tiers.get("community_min_likes"), 50.0) and hf_avg >= _safe_float(
        tiers.get("community_min_hf_avg"), 30.0
    ):
        return True

    return False


def apply_org_cap(models: List[Dict[str, Any]], max_models_per_org: Optional[int]) -> List[Dict[str, Any]]:
    """Cap the number of non-curated models kept per org, preserving input priority order."""
    if max_models_per_org is None or max_models_per_org <= 0:
        return list(models)
    counts: Dict[str, int] = {}
    kept: List[Dict[str, Any]] = []
    for item in models:
        org = str(item.get("org") or "community")
        current = counts.get(org, 0)
        if current >= max_models_per_org:
            continue
        counts[org] = current + 1
        kept.append(item)
    return kept


def read_model_ids(db_path: Path) -> set[str]:
    """Read all model_id strings from a SQLite database (empty set if missing)."""
    if not db_path.exists():
        return set()
    conn = sqlite3.connect(db_path)
    try:
        rows = conn.execute("SELECT model_id FROM models").fetchall()
        return {str(r[0]) for r in rows}
    finally:
        conn.close()


def compute_holdings_diff(
    old_db_path: Path,
    new_db_path: Path,
    min_new_models_for_release: int = 1,
) -> Dict[str, Any]:
    """Compare model_ids between old and new databases and decide release eligibility."""
    old_ids = read_model_ids(old_db_path)
    new_ids = read_model_ids(new_db_path)
    added = sorted(new_ids - old_ids)
    removed = sorted(old_ids - new_ids)
    should_release = len(added) >= max(1, int(min_new_models_for_release))
    return {
        "total_old": len(old_ids),
        "total_new": len(new_ids),
        "added_count": len(added),
        "removed_count": len(removed),
        "added_ids": added,
        "removed_ids": removed,
        "should_release": should_release,
    }


def format_release_notes(diff: Dict[str, Any], new_version: str, cutoff_date: Optional[str] = None) -> str:
    """Render concise markdown release notes summarizing added and aged-out models."""
    lines = [
        f"## BenchWarmer v{new_version}",
        "",
        f"Automated nightly holdings update: **{diff['added_count']} new model(s) added**, "
        f"**{diff['removed_count']} aged-out/dropped**, **{diff['total_new']} total models**.",
    ]
    if cutoff_date:
        lines.append(f"Rolling window cutoff: `{cutoff_date}`.")
    lines.append("")

    added = diff.get("added_ids", [])
    if added:
        lines.append("### Added Models")
        for mid in added[:50]:
            lines.append(f"- `{mid}`")
        if len(added) > 50:
            lines.append(f"- ...and {len(added) - 50} more")
        lines.append("")

    removed = diff.get("removed_ids", [])
    if removed:
        lines.append("### Aged Out / Removed")
        for mid in removed[:25]:
            lines.append(f"- `{mid}`")
        if len(removed) > 25:
            lines.append(f"- ...and {len(removed) - 25} more")
        lines.append("")

    return "\n".join(lines).strip() + "\n"


def bump_patch_version_string(version: str) -> str:
    """Increment the patch segment of a semantic version string (X.Y.Z -> X.Y.(Z+1))."""
    match = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", version.strip())
    if not match:
        raise ValueError(f"Unsupported version format: {version!r}")
    major, minor, patch = int(match.group(1)), int(match.group(2)), int(match.group(3))
    return f"{major}.{minor}.{patch + 1}"


def bump_patch_version(root_dir: Path = ROOT_DIR) -> Tuple[str, str]:
    """Bump patch version across pyproject.toml, src/benchwarmer/__init__.py, and recipe/meta.yaml."""
    pyproject = root_dir / "pyproject.toml"
    init_py = root_dir / "src" / "benchwarmer" / "__init__.py"
    meta_yaml = root_dir / "recipe" / "meta.yaml"

    py_text = pyproject.read_text(encoding="utf-8")
    m = re.search(r'(?m)^version\s*=\s*"(\d+\.\d+\.\d+)"', py_text)
    if not m:
        raise ValueError(f"Could not find version in {pyproject}")

    old_version = m.group(1)
    new_version = bump_patch_version_string(old_version)

    updated_pyproject = re.sub(
        r'(?m)^(version\s*=\s*")' + re.escape(old_version) + r'(")',
        rf"\g<1>{new_version}\g<2>",
        py_text,
        count=1,
    )
    pyproject.write_text(updated_pyproject, encoding="utf-8")

    if init_py.exists():
        init_text = init_py.read_text(encoding="utf-8")
        init_updated = re.sub(
            r'(?m)^(__version__\s*=\s*")' + re.escape(old_version) + r'(")',
            rf"\g<1>{new_version}\g<2>",
            init_text,
            count=1,
        )
        init_py.write_text(init_updated, encoding="utf-8")

    if meta_yaml.exists():
        meta_text = meta_yaml.read_text(encoding="utf-8")
        meta_updated = re.sub(
            r'(?m)^(\{%\s*set\s+version\s*=\s*")' + re.escape(old_version) + r'("\s*%\})',
            rf"\g<1>{new_version}\g<2>",
            meta_text,
            count=1,
        )
        meta_yaml.write_text(meta_updated, encoding="utf-8")

    return old_version, new_version


def main() -> int:
    parser = argparse.ArgumentParser(description="BenchWarmer holdings policy utilities")
    parser.add_argument("--bump-patch", action="store_true", help="Bump patch version across repo manifests")
    parser.add_argument("--github-output", action="store_true", help="Append version outputs to GITHUB_OUTPUT")
    parser.add_argument("--render-notes", type=str, default=None, help="Path to holdings_diff.json to render notes")
    parser.add_argument("--notes-out", type=str, default=None, help="Output markdown path for release notes")
    parser.add_argument("--version", type=str, default=None, help="Explicit version string for release notes")
    args = parser.parse_args()

    new_version = args.version
    if args.bump_patch:
        old_version, new_version = bump_patch_version(ROOT_DIR)
        print(f"Bumped version: {old_version} -> {new_version}")
        if args.github_output:
            gh_out = os.environ.get("GITHUB_OUTPUT")
            if gh_out:
                with open(gh_out, "a", encoding="utf-8") as f:
                    f.write(f"old_version={old_version}\n")
                    f.write(f"new_version={new_version}\n")

    if args.render_notes:
        diff = json.loads(Path(args.render_notes).read_text(encoding="utf-8"))
        notes = format_release_notes(diff, new_version or "0.0.0", diff.get("cutoff_date"))
        if args.notes_out:
            Path(args.notes_out).write_text(notes, encoding="utf-8")
        else:
            print(notes)

    return 0


if __name__ == "__main__":
    sys.exit(main())
