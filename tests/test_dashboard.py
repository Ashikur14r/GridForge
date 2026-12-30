"""Phase 8 tests: offline HTML dashboard integrity and compliance with Appendix M & N."""

from __future__ import annotations

from pathlib import Path

from build_dashboard import _latest_run_dir, build_dashboard

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_offline_dashboard_builds_from_saved_outputs(tmp_path: Path) -> None:
    """Dashboard must build offline from saved run outputs with mandatory labels and interactive UI."""
    out_html = build_dashboard(_latest_run_dir(), tmp_path / "index.html")
    content = out_html.read_text(encoding="utf-8")

    # Mandatory Appendix M & N disclosures, branding, SEO & traceability checks
    assert "gridtwin" not in content.lower()
    assert "GridForge" in content
    assert "synthetic scenario parameters" in content.lower()
    assert "lower bound" in content.lower()
    assert "failure case" in content.lower()
    assert "summary_metrics.csv" in content
    assert "data:image/png;base64," in content
    assert "Disallowed Claims" in content
    # Upgraded interactive & responsive UI components
    assert 'preserveAspectRatio="xMidYMid meet"' in content
    assert "ontouchmove" in content
    assert 'rel="icon"' in content
    assert 'property="og:title"' in content
    assert "toggleTheme()" in content
    assert "chartTooltip" in content
    assert "renderFamilies()" in content
    assert "openLightbox" in content
    assert "filterAssumptions" in content
