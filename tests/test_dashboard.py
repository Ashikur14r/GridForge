"""Structural DOM, accessibility, data-parity, reproducibility, and docs consistency tests."""

from __future__ import annotations

import gzip
import json
import re
from html.parser import HTMLParser
from pathlib import Path

import pandas as pd

from build_styleguide import build_styleguide
from dashboard import DEFAULT_RUN_ID, _latest_run_dir, build_dashboard, default_run_dir
from gridforge import __version__

REPO_ROOT = Path(__file__).resolve().parents[1]


class _AuditParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tags: list[tuple[str, dict[str, str]]] = []
        self.inline_handlers: list[tuple[str, str]] = []
        self.inline_styles: list[tuple[str, str]] = []
        self.ids: list[str] = []
        self.hrefs: list[str] = []
        self.headings: list[int] = []
        self.inside_main = False
        self.main_has_h1 = False
        self.table_depth = 0
        self.tables_with_caption = 0
        self.table_count = 0
        self.scripts_src: list[str] = []
        self.scripts_inline_js: int = 0
        self.stylesheets: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        ad = {k.lower(): ("" if v is None else v) for k, v in attrs}
        self.tags.append((tag, ad))
        for k in ad:
            if k.startswith("on"):
                self.inline_handlers.append((tag, k))
            if k == "style":
                self.inline_styles.append((tag, ad[k]))
        if "id" in ad and ad["id"]:
            self.ids.append(ad["id"])
        if "href" in ad:
            self.hrefs.append(ad["href"])
        if tag == "main":
            self.inside_main = True
        if tag == "h1" and self.inside_main:
            self.main_has_h1 = True
        if re.fullmatch(r"h[1-6]", tag):
            self.headings.append(int(tag[1]))
        if tag == "table":
            self.table_count += 1
            self.table_depth += 1
        if tag == "caption" and self.table_depth > 0:
            self.tables_with_caption += 1
        if tag == "script":
            stype = ad.get("type", "").lower()
            if "src" in ad:
                self.scripts_src.append(ad["src"])
            elif stype not in {"application/json", "application/ld+json"}:
                self.scripts_inline_js += 1
        if tag == "link" and ad.get("rel") == "stylesheet" and "href" in ad:
            self.stylesheets.append(ad["href"])

    def handle_endtag(self, tag: str) -> None:
        if tag == "main":
            self.inside_main = False
        if tag == "table" and self.table_depth > 0:
            self.table_depth -= 1


def _parse_html(text: str) -> _AuditParser:
    p = _AuditParser()
    p.feed(text)
    return p


def test_production_dashboard_dom_a11y_seo_and_csp(tmp_path: Path) -> None:
    """Production index.html must satisfy strict CSP, WCAG structure, SEO, and budget gates."""
    run_dir = _latest_run_dir()
    out_html = build_dashboard(run_dir, tmp_path / "index.html")
    content = out_html.read_text(encoding="utf-8")
    p = _parse_html(content)

    # Strict CSP: zero inline JS handlers, inline style= attributes, or inline <script> blocks
    assert p.inline_handlers == [], f"Inline handlers found: {p.inline_handlers}"
    assert p.inline_styles == [], f"Inline style= attributes found: {p.inline_styles}"
    assert p.scripts_inline_js == 0, "Inline executable <script> found in production HTML"
    assert len(p.scripts_src) == 2 and all(s.startswith("./assets/") for s in p.scripts_src)
    assert len(p.stylesheets) == 1 and p.stylesheets[0].startswith("./assets/")

    # Default theme and landmark structure
    html_tag = dict(next(a for t, a in p.tags if t == "html"))
    assert html_tag.get("lang") == "en"
    assert html_tag.get("data-theme") == "light"
    assert p.main_has_h1, "<h1> must be inside <main>"
    assert any(
        t == "a" and a.get("href") == "#main" and "skip-link" in a.get("class", "")
        for t, a in p.tags
    )

    # Heading hierarchy must not skip levels (e.g., h1 -> h3)
    for prev, cur in zip(p.headings, p.headings[1:], strict=False):
        assert cur <= prev + 1, f"Heading skip h{prev} -> h{cur}"

    # No duplicate IDs and all internal anchors exist
    assert len(p.ids) == len(set(p.ids)), "Duplicate id attribute detected"
    id_set = set(p.ids)
    for href in p.hrefs:
        if href.startswith("#") and len(href) > 1:
            assert href[1:] in id_set, f"Broken internal anchor: {href}"

    # Theme button must not have conflicting aria-label
    theme_btn = next(a for t, a in p.tags if t == "button" and a.get("id") == "themeBtn")
    assert "aria-label" not in theme_btn
    assert theme_btn.get("aria-pressed") == "false"

    # Figures must NOT carry role="button"; images must have alt/dims/lazy/async
    assert not any(t == "figure" and a.get("role") == "button" for t, a in p.tags)
    imgs = [a for t, a in p.tags if t == "img" and a.get("id") != "lightboxImg"]
    assert len(imgs) >= 3
    for img in imgs:
        assert img.get("alt"), f"Image missing alt: {img}"
        assert img.get("width") and img.get("height"), f"Image missing dimensions: {img}"
        assert img.get("loading") == "lazy", f"Image missing loading=lazy: {img}"
        assert img.get("decoding") == "async", f"Image missing decoding=async: {img}"

    # Accessible tables: captions, scope="col", focusable scroll regions
    assert p.table_count >= 2
    assert p.tables_with_caption == p.table_count, "Every table must have a <caption>"
    ths = [a for t, a in p.tags if t == "th"]
    assert ths and all(a.get("scope") == "col" for a in ths), "Every <th> must set scope='col'"
    table_wraps = [
        a for t, a in p.tags if t == "div" and "table-wrap" in a.get("class", "").split()
    ]
    assert len(table_wraps) >= p.table_count
    for tw in table_wraps:
        assert tw.get("tabindex") == "0" and tw.get("role") == "region"

    # Dedicated Research Details page must satisfy strict CSP & accessibility gates too
    research_html = tmp_path / "research.html"
    assert research_html.exists(), "research.html must be emitted alongside index.html"
    r_content = research_html.read_text(encoding="utf-8")
    rp = _parse_html(r_content)
    assert rp.inline_handlers == [], f"Inline handlers in research.html: {rp.inline_handlers}"
    assert rp.inline_styles == [], f"Inline styles in research.html: {rp.inline_styles}"
    assert rp.scripts_inline_js == 0, "Inline executable <script> in research.html"
    assert rp.main_has_h1, "<h1> must be inside <main> on research.html"
    assert rp.table_count >= 7 and rp.tables_with_caption == rp.table_count
    assert len(rp.ids) == len(set(rp.ids)), "Duplicate IDs in research.html"
    r_id_set = set(rp.ids)
    for href in rp.hrefs:
        if href.startswith("#") and len(href) > 1:
            assert href[1:] in r_id_set, f"Broken internal anchor in research.html: {href}"
    assert "./research.html" in content, "Main page must link to ./research.html"

    # Guard against stale contradictions & internal drafting notes on all public pages
    for label, txt in (("index.html", content), ("research.html", r_content)):
        assert "Appendix" not in txt, f"Internal 'Appendix' note leaked into {label}"
        assert "Handover Note" not in txt, f"Internal 'Handover Note' leaked into {label}"
        assert "Open decision" not in txt, f"Internal 'Open decision' leaked into {label}"
        assert "does not evaluate equipment payback" not in txt, (
            f"Payback contradiction found in {label}"
        )

    # Real buttons for chart legend toggles
    legend_btns = [a for t, a in p.tags if t == "button" and "data-series" in a]
    assert len(legend_btns) == 6
    assert all(a.get("aria-pressed") == "true" for a in legend_btns)

    # SEO & social artifacts
    for needle in (
        'rel="canonical"',
        'name="theme-color"',
        'property="og:image:width"',
        'property="og:image:height"',
        'property="og:image:alt"',
        'type="application/ld+json"',
        'rel="icon"',
        'rel="apple-touch-icon"',
    ):
        assert needle in content, f"Missing SEO tag: {needle}"
    for fname in (
        "robots.txt",
        "sitemap.xml",
        "favicon.svg",
        "apple-touch-icon.png",
        "og_card.png",
    ):
        assert (tmp_path / fname).exists(), f"Missing generated SEO artifact: {fname}"

    # Performance budgets (web HTML + research HTML + gzipped + WebP figures + offline single-file backup)
    raw_size = out_html.stat().st_size
    r_size = research_html.stat().st_size
    gz_size = len(gzip.compress(content.encode("utf-8"), compresslevel=6))
    assert raw_size < 85_000, f"Streamlined index.html too large: {raw_size:,} bytes"
    assert r_size < 110_000, f"research.html too large: {r_size:,} bytes"
    assert gz_size < 30_000, f"Web index.html gzipped too large: {gz_size:,} bytes"

    webp_total = sum(f.stat().st_size for f in (tmp_path / "assets" / "figures").glob("*.webp"))
    assert webp_total < 450_000, f"Total WebP figures too large: {webp_total:,} bytes"

    offline_html = tmp_path / "gridforge_offline.html"
    assert offline_html.exists()
    assert offline_html.stat().st_size < 950_000, (
        f"Offline HTML too large: {offline_html.stat().st_size:,} bytes"
    )
    offline_text = offline_html.read_text(encoding="utf-8")
    assert "data:image/webp;base64," in offline_text
    assert "Appendix" not in offline_text and "Handover Note" not in offline_text
    assert "gridtwin" not in content.lower()
    assert "gridtwin" not in r_content.lower()
    assert "gridtwin" not in offline_text.lower()

    # Self-hosted Geist variable font: preloaded hashed woff2 for web, base64-inlined offline
    font_preloads = [
        a for t, a in p.tags if t == "link" and a.get("rel") == "preload" and a.get("as") == "font"
    ]
    assert len(font_preloads) == 1 and font_preloads[0].get("href", "").startswith(
        "./assets/fonts/geist-sans."
    ), "Font preload link missing or not pointing at the hashed font asset"
    web_fonts = list((tmp_path / "assets" / "fonts").glob("geist-sans.*.woff2"))
    assert len(web_fonts) == 1 and web_fonts[0].stat().st_size > 10_000
    assert (tmp_path / "assets" / "fonts" / "Geist-OFL.txt").exists(), "Font license missing"
    web_css = (tmp_path / p.stylesheets[0]).read_text(encoding="utf-8")
    assert f"./fonts/{web_fonts[0].name}" in web_css
    assert "__GEIST_FONT_URL__" not in web_css and "__GEIST_FONT_URL__" not in offline_text
    assert "data:font/woff2;base64," in offline_text
    assert offline_html.stat().st_size >= web_fonts[0].stat().st_size


def test_dashboard_data_parity_and_kpi_units(tmp_path: Path) -> None:
    """Verify embedded numbers & KPI labels match the frozen CSV artifacts exactly."""
    run_dir = _latest_run_dir()
    out_html = build_dashboard(run_dir, tmp_path / "index.html")
    content = out_html.read_text(encoding="utf-8")

    summary_df = pd.read_csv(run_dir / "summary_metrics.csv")
    paired_df = pd.read_csv(run_dir / "paired_comparisons.csv")
    p3_p2 = paired_df[
        (paired_df["policy_a"] == "P3_stoch_mpc")
        & (paired_df["policy_b"] == "P2_det_mpc")
        & (paired_df["metric"] == "total_objective_bdt")
    ].iloc[0]
    p3_p1b = paired_df[
        (paired_df["policy_a"] == "P3_stoch_mpc")
        & (paired_df["policy_b"] == "P1b_tuned_30")
        & (paired_df["metric"] == "total_objective_bdt")
    ].iloc[0]
    p3_row = summary_df[summary_df["policy_name"] == "P3_stoch_mpc"].iloc[0]

    assert f"{float(p3_p2['mean_diff']):+.2f}" in content
    assert f"{float(p3_p1b['mean_diff']):+.2f}" in content
    assert f"{float(p3_row['mean_crit_ens_kwh']):.4f}" in content
    assert "Mean Unmet Critical Load (P3)" in content
    assert "kWh / run" in content
    assert "Flip Point" not in content
    assert "directional clue only" not in content

    # Embedded bootstrap JSON carries byte-identical summary_metrics.csv
    match = re.search(
        r'<script type="application/json" id="gf-bootstrap">(.*?)</script>', content, re.DOTALL
    )
    assert match is not None
    boot = json.loads(match.group(1))
    disk_csv = (run_dir / "summary_metrics.csv").read_text(encoding="utf-8")
    assert boot["summaryCsv"] == disk_csv

    # Fetchable timelines JSON exists and matches bootstrap path
    tl_path = tmp_path / boot["timelinesUrl"].lstrip("./")
    assert tl_path.exists()
    tl_data = json.loads(tl_path.read_text(encoding="utf-8"))
    assert "p3_failure_case" in tl_data and "example_high_stress" in tl_data

    # Compare-mode wrapper must toggle .hidden class (not inline style fighting !important)
    js_files = list((tmp_path / "assets").glob("app.*.js"))
    assert len(js_files) == 1
    js_text = js_files[0].read_text(encoding="utf-8")
    assert 'compareWrap.classList.remove("hidden")' in js_text
    assert 'singleWrap.classList.add("hidden")' in js_text


def test_dashboard_build_is_byte_reproducible(tmp_path: Path) -> None:
    """Consecutive builds must emit byte-identical HTML, offline backup, and hashed assets."""
    run_dir = default_run_dir()
    dir_a = tmp_path / "a"
    dir_b = tmp_path / "b"
    build_dashboard(run_dir, dir_a / "index.html")
    build_dashboard(run_dir, dir_b / "index.html")

    for rel in (
        "index.html",
        "research.html",
        "gridforge_offline.html",
        "robots.txt",
        "sitemap.xml",
        "favicon.svg",
        "apple-touch-icon.png",
    ):
        assert (dir_a / rel).read_bytes() == (dir_b / rel).read_bytes(), f"Non-deterministic: {rel}"

    assets_a = sorted(p.relative_to(dir_a) for p in (dir_a / "assets").rglob("*") if p.is_file())
    assets_b = sorted(p.relative_to(dir_b) for p in (dir_b / "assets").rglob("*") if p.is_file())
    assert assets_a == assets_b
    for rel in assets_a:
        assert (dir_a / rel).read_bytes() == (dir_b / rel).read_bytes(), f"Asset drift: {rel}"


def test_docs_and_ops_consistency() -> None:
    """Guard against URL, version, CI, duplicate-report, and dead-workflow drift."""
    assert not (REPO_ROOT / ".github" / "workflows" / "pages.yml").exists()
    assert not (
        REPO_ROOT
        / "reports"
        / "experiment_results"
        / "v1_3_exploratory"
        / "V1_3_ADDENDUM_REPORT.md"
    ).exists()

    pyproject = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    citation = (REPO_ROOT / "CITATION.cff").read_text(encoding="utf-8")
    changelog = (REPO_ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    pitch = (REPO_ROOT / "docs" / "HACKATHON_PITCH.md").read_text(encoding="utf-8")
    handover = (REPO_ROOT / "docs" / "GridForge_Project_Handover_Note.md").read_text(
        encoding="utf-8"
    )
    addendum = (REPO_ROOT / "reports" / "V1_3_ADDENDUM_REPORT.md").read_text(encoding="utf-8")

    # Single version alignment
    assert f'version = "{__version__}"' in pyproject
    assert f'version: "{__version__}"' in citation
    assert f"## [{__version__}]" in changelog

    # No dead URLs or stale counts
    for doc_name, txt in (
        ("README.md", readme),
        ("CHANGELOG.md", changelog),
        ("HACKATHON_PITCH.md", pitch),
        ("Handover", handover),
    ):
        assert "gridforge-ashikur3" not in txt, f"Dead URL in {doc_name}"
        assert "github.io/GridForge" not in txt, f"Dead Pages URL in {doc_name}"

    assert "[+11.41, +37.58]" in readme
    assert "21/21" not in pitch
    assert "lowest P95 (`3535.71`" not in addendum
    assert 'requires-python = ">=3.12"' in pyproject
    assert "pillow>=" in pyproject
    assert (REPO_ROOT / "tests" / "audit" / "browser_audit.mjs").exists()
    assert (REPO_ROOT / "tests" / "audit" / "package-lock.json").exists()
    ci_yml = (REPO_ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "permissions:" in ci_yml and "contents: read" in ci_yml


def test_latest_run_dir_handles_missing_naive_and_aware_timestamps(
    tmp_path: Path, monkeypatch: object
) -> None:
    """_latest_run_dir must safely compare missing, naive, and timezone-aware run_utc values."""
    import dashboard.build as db_build

    exp = tmp_path / "reports" / "experiment_results"
    for name, payload in (
        ("run_missing", {}),
        ("run_naive", {"run_utc": "2026-01-01T00:00:00"}),
        ("run_aware_newer", {"run_utc": "2026-06-01T12:00:00Z"}),
    ):
        d = exp / name
        d.mkdir(parents=True)
        (d / "metadata.json").write_text(json.dumps(payload), encoding="utf-8")

    monkeypatch.setattr(db_build, "REPO_ROOT", tmp_path)  # type: ignore[attr-defined]
    assert _latest_run_dir().name == "run_aware_newer"


def test_vercel_security_headers_and_site_dir() -> None:
    """vercel.json must serve only whitelisted site/ with strict CSP (no unsafe-inline) & HSTS."""
    cfg = json.loads((REPO_ROOT / "vercel.json").read_text(encoding="utf-8"))
    assert cfg["outputDirectory"] == "site"
    global_hdrs = {
        kv["key"]: kv["value"]
        for kv in next(h for h in cfg["headers"] if h["source"] == "/(.*)")["headers"]
    }
    csp = global_hdrs["Content-Security-Policy"]
    assert "script-src 'self'" in csp
    assert "style-src 'self'" in csp
    assert "unsafe-inline" not in csp
    assert "Strict-Transport-Security" in global_hdrs
    assert global_hdrs["X-Content-Type-Options"] == "nosniff"
    assert global_hdrs["X-Frame-Options"] == "DENY"
    assert "Referrer-Policy" in global_hdrs
    assert "Permissions-Policy" in global_hdrs


def test_frozen_run_sha256_manifests() -> None:
    """Verify SHA256SUMS manifests protect all frozen experiment outputs."""
    import hashlib

    for sub in ("run_b160db1a", "v1_3_exploratory", "v1_5_research"):
        run_dir = REPO_ROOT / "reports" / "experiment_results" / sub
        manifest = run_dir / "SHA256SUMS"
        assert manifest.exists(), f"Missing SHA256SUMS in {sub}"
        recorded: dict[str, str] = {}
        for line in manifest.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            digest, fname = line.split("  ", 1)
            recorded[fname] = digest
            target = run_dir / fname
            assert target.exists(), f"Missing file listed in {sub}/SHA256SUMS: {fname}"
            actual = hashlib.sha256(target.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
            assert actual == digest, f"SHA-256 mismatch for {sub}/{fname}"
        actual_files = {p.name for p in run_dir.iterdir() if p.is_file() and p.name != "SHA256SUMS"}
        assert set(recorded) == actual_files, (
            f"Unlisted files in {sub}: {actual_files ^ set(recorded)}"
        )


def test_default_run_pinned_and_styleguide_data_parity(tmp_path: Path) -> None:
    """Verify default run pinning, timezone-safe latest lookup, and styleguide figure parity."""
    assert default_run_dir().name == DEFAULT_RUN_ID == "run_b160db1a"
    assert _latest_run_dir().name.startswith("run_")

    out = build_styleguide(tmp_path / "styleguide.html")
    sg_text = out.read_text(encoding="utf-8")
    assert "__GEIST_FONT_URL__" not in sg_text
    assert "data:font/woff2;base64," in sg_text

    # Confirm key sample figures stay synced with frozen run_b160db1a
    for expected in (
        "2,534.02",
        "2,520.53",
        "2,553.27",
        "−189.21",
        "+32.74",
        "0.0080",
        "18 / 135",
        "60.0%",
    ):
        assert expected in sg_text, f"Styleguide drifted — missing {expected}"


def test_review_disclosures_and_erratum_present() -> None:
    """Guard against regressions on payback formula label, 7-day breakdown, hybrid disclosure & erratum."""
    index_html = (REPO_ROOT / "site" / "index.html").read_text(encoding="utf-8")
    research_html = (REPO_ROOT / "site" / "research.html").read_text(encoding="utf-8")
    offline_html = (REPO_ROOT / "site" / "gridforge_offline.html").read_text(encoding="utf-8")
    prereg = (REPO_ROOT / "docs" / "PREREGISTRATION.md").read_text(encoding="utf-8")

    assert "not simulator output" in index_html
    assert "designed after" in index_html
    assert "post-hoc" in index_html

    for name, txt in (("research.html", research_html), ("gridforge_offline.html", offline_html)):
        assert "Formula Estimate" in txt, f"Missing Formula Estimate label in {name}"
        assert "not simulator output" in txt, f"Missing non-simulator note in {name}"
        assert "3.23 h/day" in txt, f"Missing recharge note in {name}"
        assert "+23.15 BDT/day" in txt, f"Missing 7-day diagnostic in {name}"
        assert "designed after" in txt, f"Missing post-hoc hybrid disclosure in {name}"

    assert "Erratum" in prereg
    assert "225,000" in prereg


def test_css_tokens_links_packaging_and_styleguide_a11y() -> None:
    """Prevent undefined CSS custom properties, stale placeholders, broken cross-page anchors, and packaging gaps."""
    css = (REPO_ROOT / "src" / "dashboard" / "assets" / "dashboard.css").read_text(encoding="utf-8")
    js = (REPO_ROOT / "src" / "dashboard" / "assets" / "dashboard.js").read_text(encoding="utf-8")
    defined_vars = set(re.findall(r"(--[a-z0-9-]+)\s*:", css))
    used_css_vars = set(re.findall(r"var\((--[a-z0-9-]+)", css))
    used_js_vars = set(re.findall(r'get\("(--[a-z0-9-]+)"', js))
    assert not (used_css_vars - defined_vars), (
        f"Undefined CSS vars in dashboard.css: {sorted(used_css_vars - defined_vars)}"
    )
    assert not (used_js_vars - defined_vars), (
        f"Undefined CSS vars in dashboard.js: {sorted(used_js_vars - defined_vars)}"
    )

    site_dir = REPO_ROOT / "site"
    page_ids: dict[str, set[str]] = {}
    for fname in ("index.html", "research.html", "gridforge_offline.html"):
        raw = (site_dir / fname).read_text(encoding="utf-8")
        no_script = re.sub(r"<script[^>]*>.*?</script>", "", raw, flags=re.S)
        unreplaced = re.findall(r"\$[a-z][a-z0-9_]{2,}", no_script)
        assert not unreplaced, f"Unreplaced template tokens in {fname}: {unreplaced}"
        parsed = _parse_html(raw)
        page_ids[fname] = set(parsed.ids)

    research_html = (site_dir / "research.html").read_text(encoding="utf-8")
    for tag in ('property="og:title"', 'property="og:image"', 'name="twitter:card"'):
        assert tag in research_html, f"Missing social meta tag on research.html: {tag}"
    assert "pip install -r requirements-dev.txt" in research_html

    for fname in ("index.html", "research.html"):
        parsed = _parse_html((site_dir / fname).read_text(encoding="utf-8"))
        for href in parsed.hrefs:
            if href.startswith("./") and ".html#" in href:
                target_name, frag = href[2:].split("#", 1)
                assert frag in page_ids.get(target_name, set()), (
                    f"Broken cross-page anchor in {fname}: {href}"
                )

    sg_parsed = _parse_html((REPO_ROOT / "docs" / "styleguide.html").read_text(encoding="utf-8"))
    assert sg_parsed.table_count >= 1
    assert sg_parsed.tables_with_caption == sg_parsed.table_count, (
        "Every styleguide table must have a <caption>"
    )

    pyproject = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert "py-modules" in pyproject
    assert '"build_dashboard"' in pyproject and '"audit_pgcb"' in pyproject

    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    assert "not capital payback" not in readme
