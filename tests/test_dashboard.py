"""Phase 8 tests: offline HTML dashboard integrity and compliance with Appendix M."""

from __future__ import annotations

from pathlib import Path

from build_dashboard import build_dashboard

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_offline_dashboard_builds_from_saved_outputs(tmp_path: Path) -> None:
    """Dashboard must build offline from saved run outputs with mandatory labels and disclosures."""
    runs = sorted((REPO_ROOT / "reports" / "experiment_results").glob("run_*"))
    assert runs, "Expected at least one saved run_* directory under reports/experiment_results/"
    out_html = build_dashboard(runs[-1], tmp_path / "dashboard.html")
    content = out_html.read_text(encoding="utf-8")

    # Mandatory Appendix M disclosures & traceability checks
    assert "synthetic scenario parameters" in content.lower()
    assert "lower bound" in content.lower()
    assert "failure case" in content.lower()
    assert "summary_metrics.csv" in content
    assert "data:image/png;base64," in content
    assert "Disallowed Claims" in content
