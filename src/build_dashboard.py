"""Backward-compatible CLI entrypoint for the modular GridForge dashboard builder."""

from __future__ import annotations

import sys
from pathlib import Path

from dashboard.build import (
    DEFAULT_RUN_ID,
    PRACTICAL_THRESHOLD_BDT,
    REPO_ROOT,
    SITE_URL,
    _latest_run_dir,
    build_dashboard,
    default_run_dir,
)

__all__ = [
    "DEFAULT_RUN_ID",
    "PRACTICAL_THRESHOLD_BDT",
    "SITE_URL",
    "_latest_run_dir",
    "build_dashboard",
    "default_run_dir",
    "main",
]


def main() -> None:
    run_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else default_run_dir()
    out_path = build_dashboard(run_dir, REPO_ROOT / "reports" / "index.html")
    offline_path = out_path.with_name("gridforge_offline.html")
    print(
        f"Built dashboard from {run_dir} -> {out_path} ({out_path.stat().st_size:,} bytes) "
        f"+ offline backup {offline_path} ({offline_path.stat().st_size:,} bytes)"
    )


if __name__ == "__main__":
    main()
