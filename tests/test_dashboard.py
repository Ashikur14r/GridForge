"""Phase 8 tests: offline HTML dashboard integrity, Group 1 polish, and CSV parity."""

from __future__ import annotations

import json
import re
from pathlib import Path

from build_dashboard import _latest_run_dir, build_dashboard

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_offline_dashboard_builds_from_saved_outputs(tmp_path: Path) -> None:
    """Dashboard must default to light mode, pass Group 1 checks, and match saved CSV."""
    run_dir = _latest_run_dir()
    out_html = build_dashboard(run_dir, tmp_path / "index.html")
    content = out_html.read_text(encoding="utf-8")

    # Light mode default
    assert 'data-theme="light"' in content

    # Plain-English strategy names
    for friendly_name in (
        "Basic Fixed Rule",
        "Tuned Threshold Rule",
        "Evening-Reserve Rule",
        "Single-Forecast Planner",
        "Uncertainty-Aware Planner",
        "Hindsight Theoretical Best",
    ):
        assert friendly_name in content, f"Missing plain-English strategy name: {friendly_name}"

    # P0/P1 + Group 1 terminology, UX & qualification checks
    for required in (
        "Average Total Objective",
        "Runs with Unmet Critical Load",
        "95th Percentile (P95)",
        "All Critical Served (%)",
        "Unmet Non-Critical (kWh)",
        "Battery Throughput",
        "Explore an Outage",
        "Inspect Failure Case (P1b vs P3)",
        "openFailureComparison",
        "scrollIntoView",
        'data-series="outage"',
        'data-series="soc"',
        "lightbox-close",
        "compareWinnerBanner",
        "Full CI ≥ 25 BDT",
        "Mean ≥ 25 (CI straddles)",
        "Below 25 BDT",
        "Reset",
        "Block-Aware Statistical Check",
        "block-incidence weighted cluster bootstrap",
        "Cost-Component Breakdown",
        "SOC (State of Charge)",
        "ENS (Energy Not Served)",
        "MPC (Model Predictive Control)",
        "P95 (95th Percentile)",
        "below the pre-registered 25 BDT practical threshold",
        "Solver Runtime",
        "time.perf_counter()",
        "archive.ics.uci.edu/dataset/1175",
        "BPDB",
        "Swipe table horizontally",
        "10-Second TL;DR",
        "Which Strategy Should a Shop Actually Pick?",
        "Reproduce This Result",
        "outageHatch_",
        "backToTopBtn",
        "position: sticky",
        "og_card.png",
        "PREREGISTRATION.md",
        "v1.3 Exploratory Addendum",
        "refuted at N=54",
        "+32.91 BDT",
        "16.13",
        "135",
        "PRICE_AND_EQUIPMENT_SOURCES.md",
        "2024-07-01",
        "338",
        "200",
    ):
        assert required in content, f"Missing required element: {required}"

    # Must NOT retain stale directional-clue contradiction or dead GitHub Pages links
    assert "directional clue only" not in content
    assert "github.io/GridForge" not in (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    assert "github.io/GridForge" not in (REPO_ROOT / "docs" / "HACKATHON_PITCH.md").read_text(encoding="utf-8")

    # Verify compacted payload & generated OG card (6 lossless base64 PNGs kept for 100% offline view)
    og_card = REPO_ROOT / "reports" / "og_card.png"
    assert og_card.exists() and og_card.stat().st_size > 10_000
    assert out_html.stat().st_size < 1_450_000, f"Dashboard too large: {out_html.stat().st_size:,} bytes"
    tl_match = re.search(r"const TIMELINES = (\{.*?\});\n", content)
    assert tl_match is not None and len(tl_match.group(1)) < 200_000

    # Must NOT retain overclaimed "Flip Point" badge/headline
    assert "Flip Point" not in content

    # Mandatory Appendix M & N disclosures, branding, SEO & traceability checks
    assert "gridtwin" not in content.lower()
    assert "GridForge" in content
    assert "synthetic scenarios" in content.lower()
    assert "lower bound" in content.lower()
    assert "failure case" in content.lower()
    assert "data:image/png;base64," in content
    assert "What This Does NOT Claim" in content
    assert 'preserveAspectRatio="xMidYMid meet"' in content
    assert "ontouchmove" in content
    assert 'rel="icon"' in content
    assert 'property="og:title"' in content
    assert "toggleTheme()" in content
    assert "toggleCompare()" in content
    assert "resetExplorer()" in content
    assert "chartTooltip" in content
    assert "renderFamilies()" in content
    assert "openLightbox" in content
    assert "filterAssumptions" in content
    assert "github.com/Ashikur14r/GridForge" in content

    # Embedded SUMMARY_CSV must match summary_metrics.csv byte-for-byte
    match = re.search(r"const SUMMARY_CSV = (\".*?\");\n", content)
    assert match is not None, "Could not locate embedded SUMMARY_CSV"
    embedded_csv = json.loads(match.group(1))
    disk_csv = (run_dir / "summary_metrics.csv").read_text(encoding="utf-8")
    assert embedded_csv == disk_csv
