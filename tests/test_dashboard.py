"""Phase 8 tests: offline HTML dashboard integrity and plain-English light-mode compliance."""

from __future__ import annotations

from pathlib import Path

from build_dashboard import _latest_run_dir, build_dashboard

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_offline_dashboard_builds_from_saved_outputs(tmp_path: Path) -> None:
    """Dashboard must default to light mode, use plain-English names, and pass Appendix M/N checks."""
    out_html = build_dashboard(_latest_run_dir(), tmp_path / "index.html")
    content = out_html.read_text(encoding="utf-8")

    # Light mode default
    assert 'data-theme="light"' in content
    # Plain-English clarity checks (no cryptic bare codes without names)
    assert "How It Works" in content or "Real National Grid Context" in content
    for friendly_name in (
        "Basic Fixed Rule",
        "Tuned Threshold Rule",
        "Evening-Reserve Rule",
        "Single-Forecast Planner",
        "Uncertainty-Aware Planner",
        "Hindsight Theoretical Best",
    ):
        assert friendly_name in content, f"Missing plain-English strategy name: {friendly_name}"

    # Mandatory Appendix M & N disclosures, branding, SEO & traceability checks
    assert "gridtwin" not in content.lower()
    assert "GridForge" in content
    assert "synthetic scenarios" in content.lower()
    assert "lower bound" in content.lower()
    assert "failure case" in content.lower()
    assert "summary_metrics.csv" in content
    assert "data:image/png;base64," in content
    assert "What This Does NOT Claim" in content
    # Responsive & interactive UI components
    assert 'preserveAspectRatio="xMidYMid meet"' in content
    assert "ontouchmove" in content
    assert 'rel="icon"' in content
    assert 'property="og:title"' in content
    assert "toggleTheme()" in content
    assert "chartTooltip" in content
    assert "renderFamilies()" in content
    assert "openLightbox" in content
    assert "filterAssumptions" in content
