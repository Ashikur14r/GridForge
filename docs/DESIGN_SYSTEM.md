# GridForge Design System — "Quiet Precision"

This is the canonical style guide for the GridForge dashboard
(`site/index.html` and the single-file offline backup `site/gridforge_offline.html`). It documents the
visual language, the tokens that implement it, the anatomy of every component,
and the rules for extending the page without breaking its calm, data-first tone.

- **Implementation:** `src/dashboard/assets/dashboard.css` (tokens are the CSS custom properties in section 1 of that file).
- **Visual reference:** open [`docs/styleguide.html`](styleguide.html) in any browser — it is a standalone, self-contained gallery generated from the real stylesheet by `src/build_styleguide.py` (`python src/build_styleguide.py`).
- **Markup:** `src/dashboard/assets/template.html`, `src/dashboard/tables.py`, `src/dashboard/assets/dashboard.js`.

The page is a research instrument, not a marketing landing page. Every pixel
should help a reader trust the numbers or move through the evidence; anything
that does neither is decoration and should be removed.

---

## 1. Principles

1. **Air over outlines ("Air & Scale").** Depth comes from tone and ambient
   shadow, not from drawing lines around everything. Surfaces step
   page (`--bg`) → white card (`--card`) → inset tile (`--card-2`). Hairlines
   are reserved for where they carry meaning: table row dividers, an open
   disclosure, a callout's accent rule.
2. **Scale that speaks.** One large editorial display size for the hero
   question, fluid section titles, 16 px body and 14 px dense data, and big
   tabular KPI numbers. If a number matters, it should be visibly larger than
   its label.
3. **One accent, semantic colour only for meaning.** Cobalt marks actions,
   links, focus, and the active state. Green / amber / red / violet appear only
   when they encode an outcome (better, mixed, worse, oracle bound) — never as
   ornament.
4. **Editorial first view.** The hero is typography, three facts, two actions,
   three KPI sheets, and the evidence. No background effects, no floating
   panels, no decorative shapes.
5. **One surface hierarchy.** Page (`--bg`) → section / KPI / figure card
   (`--card`) → nested tile, control, table header, chart well (`--card-2` or
   `--chart-bg`). Never stack more than three levels.
6. **Numbers are the heroes.** Values use tabular lining figures, tight
   tracking, and generous size; labels stay quiet and small.
7. **Documented evidence, always.** Every section header carries its evidence
   tag (`simulation_result`, `derived_feature`, …) and every claim is labelled
   in the copy. The UI never implies a real-world measurement it did not make.
8. **Quiet precision over novelty.** Hover states are subtle, motion is short
   and eased, and nothing moves unless the user asked it to.

---

## 2. Colour

### 2.1 Core tokens

| Token | Light | Dark | Use |
| --- | --- | --- | --- |
| `--bg` | `#f2f4f7` | `#08090c` | Page canvas, footer, top-bar wash base |
| `--card` | `#ffffff` | `#111318` | Section cards, KPI sheets, controls, buttons, tables |
| `--card-2` | `#f5f6f8` | `#0c0e13` | Inset tiles: nested cards, table headers, `<details>`, tips, chart well |
| `--card-3` | `#eceef2` | `#1a1d24` | Hover wash, neutral badge, nested-card hover |
| `--chart-bg` | `#f5f6f8` | `#0c0e13` | Chart shell behind the SVG |
| `--border` | `#c9d0da` | `rgba(255,255,255,.17)` | Reserved for explicit 1 px outlines; not used on default surfaces |
| `--border-soft` | `#e8ebf0` | `rgba(255,255,255,.08)` | Meaningful dividers only: table rows, open disclosure, provenance rule |
| `--border-strong` | `#1d4ed8` | `#8ab4ff` | Table total-row top rule |
| `--text` | `#0b1220` | `#f2f4f7` | Headings, values, primary copy |
| `--muted` | `#475467` | `#a9b2bf` | Lead paragraphs, card body copy, secondary labels |
| `--subtle` | `#667085` | `#8b95a5` | Captions, eyebrows, table headers, units |

### 2.2 Accent and semantic tokens

| Token | Light | Dark | Meaning |
| --- | --- | --- | --- |
| `--accent` | `#1d4ed8` | `#2563eb` | Primary actions, links, active indicators, focus ring |
| `--accent-hover` | `#1e40af` | `#1d4ed8` | Hover state of primary actions |
| `--accent-ink` | `#1e40af` | `#8ab4ff` | Accent-coloured **text** on light/dark surfaces (accessible link ink) |
| `--on-accent` | `#ffffff` | `#ffffff` | Text and icons on `--accent` |
| `--accent-soft` | `#eaf0ff` | `rgba(96,165,250,.14)` | Tinted backgrounds: active policy card, total row, step numbers, mobile active pill |
| `--accent-2` / `--accent-2-soft` | `#6d28d9` / `#f1edff` | `#a78bfa` / `rgba(167,139,250,.13)` | Hindsight Theoretical Best (`P4`) only |
| `--good` / `--good-soft` | `#047857` / `#e6f6ef` | `#34d399` / `rgba(52,211,153,.12)` | Better than baseline / confirmed / featured strategy |
| `--warn` / `--warn-soft` | `#a64b07` / `#fdf1de` | `#fbbf24` / `rgba(251,191,36,.12)` | Mixed result, not-significant note, affected runs |
| `--bad` / `--bad-soft` | `#b91c1c` / `#fdeeee` | `#f87171` / `rgba(248,113,113,.12)` | Worse outcome, "avoid deploying", warning emphasis |
| `--banner-bg` / `--banner-text` | `#fdf6e9` / `#6b4a12` | `rgba(251,191,36,.07)` / `#fde68a` | Amber notice fill and copy (scope notice, caveat, honesty note) |
| `--banner-border` | `#ecd9b0` | `rgba(251,191,36,.22)` | Reserved for outlined amber variants; the default notice uses only the 3 px left rule |
| `--badge-eng-*` | `#e7efff` / `#1e40af` | `rgba(96,165,250,.18)` / `#dbeafe` | Evidence: engineering assumption |
| `--badge-scn-*` | `#fdf0d6` / `#8a4a06` | `rgba(251,191,36,.16)` / `#fde68a` | Evidence: scenario parameter |
| `--badge-der-*` | `#dff5ec` / `#065f46` | `rgba(52,211,153,.15)` / `#a7f3d0` | Evidence: derived feature |
| `--tooltip-bg` / `--tooltip-fg` | `#141922` / `#f3f5f8` | `#1a202b` / `#f3f5f8` | Chart tooltip, dark on both themes |
| `--code-bg` / `--code-fg` | `#0f172a` / `#e2e8f0` | `#05070b` / `#dbe4f0` | Reproduction `<pre>` blocks |

**Rules**

- Raw hex values live only in the token blocks at the top of `dashboard.css`.
  Components must reference variables.
- `--accent` is for fills, rules, and dots. `--accent-ink` is for text on
  `--bg` / `--card` / `--accent-soft`. Do not put `--subtle` text on
  `--accent-soft` (it falls below 4.5:1 — the `.row-total` footer uses
  `--muted` for this reason).
- Light `--warn` is `#a64b07` so amber badges clear 4.5:1 on `--warn-soft`
  (`#fdf1de`) and on `--banner-bg` at 12 px. Do not darken `--warn-soft` back
  toward `#fde9c8` without re-running axe.
- Green/red/amber never label a strategy that is not "good/bad" on the metric
  being shown. `P3` is green only when the number genuinely favours it.
- Chart colours (`--c-grid`, `--c-gen`, `--c-soc`, `--c-load`, `--c-unmet`,
  `--c-outage-*`, `--c-gridline`, `--c-axis-*`, `--swatch-bookmark`) are a
  separate semantic palette read by `dashboard.js` through `getComputedStyle`;
  keep both themes in sync.

### 2.3 Contrast contract

- Body text and any essential label: **≥ 4.5:1** against its actual background.
- Large text (≥ 24 px or ≥ 19 px bold) and UI graphics: **≥ 3:1**.
- Focus ring: `--focus` (`#1d4ed8` light, `#8ab4ff` dark), 2 px solid, 2 px offset.
- Any new colour pairing must keep the automated axe-core audit at **0
  violations** in both themes (`audit/probe_v3.js`).

---

## 3. Typography

**Family:** self-hosted **Geist Sans** variable (100–900), latin subset, 28 KB
woff2, `font-display: swap`, fallback `"Segoe UI Variable Display", "Segoe UI",
system-ui, -apple-system, "Helvetica Neue", Arial, sans-serif`.
**Monospace** (codes, tags, provenance pills, `pre`): `ui-monospace,
"SFMono-Regular", "Cascadia Code", "JetBrains Mono", Menlo, Consolas, monospace`.

| Token | Size | Typical role |
| --- | --- | --- |
| `--text-xs` | 12 px / 0.75 rem | Eyebrows, table headers, badges, legend micro-copy, units |
| `--text-sm` | 14 px / 0.875 rem | Table cells, card body, captions, helper copy, controls |
| `--text-base` | 16 px / 1 rem | Body copy, section descriptions, CTA text |
| `--text-md` | 18 px / 1.125 rem | Hero lead, card titles (`.guide-card h3`) |
| `--text-lg` | 20 px / 1.25 rem | Sub-headings (`.subhead`) |
| `--text-xl` | 24 px / 1.5 rem | Policy card values, small display |
| `--text-2xl` | `clamp(1.75rem, 1.45rem + 1.2vw, 2.375rem)` — 28–38 px | Section titles (`.sec-head h2`) |
| `--text-display` | `clamp(2.5rem, 1.5rem + 3.6vw, 4rem)` — 40–64 px | Hero `<h1>` only |

**Rules**

- Headings: weight **650** (hero `660`), tight tracking (`-0.035em` to
  `-0.045em` on display, `-0.02em` on card titles), `text-wrap: balance` on the
  hero and section titles.
- Body copy: 16 px / 1.6–1.65, colour `--muted`; dense data 14 px. `<strong>`
  inside paragraphs switches to `--text` at weight 650.
- Numerals: `font-variant-numeric: tabular-nums lining-nums` on every value,
  metric strip, KPI, table number, chart readout, and policy card value.
- Eyebrows / micro-labels: 12 px, weight 600, uppercase, `letter-spacing: .09em`,
  preceded by a 7 px accent dot (CSS `::before`, top-aligned to the first line
  so it stays put when the label wraps on phones), never an emoji.
- Body measure: hero lead `max-width: 62ch`; section description `70ch`;
  provenance note `88ch`. Do not let paragraphs run the full card width.
- Display text never goes below 30 px on a 360 px phone (hero clamps to
  1.9rem–2.5rem at ≤ 760 px); section titles bottom out at 1.625rem at ≤ 560 px.
- Monospace is reserved for identifiers, evidence tags, and code — never for
  prose or big numbers.

---

## 4. Spacing, layout and grid

**Spacing scale (4 px base):** `4 · 8 · 12 · 16 · 20 · 24 · 28 · 32 · 40 · 48 ·
64 · 80 px` (`--space-1 … --space-8`, `--space-10/12/16/20`). Use the scale for
padding and gaps; avoid arbitrary values unless optically correcting an icon.

- **Page shell:** `main { max-width: 1168px; padding: 0 24px 96px; }`; footer
  shares the same max width with no top rule.
- **Top bar:** full-width sticky rail, inner content aligned to the same
  1120 px optical column, minimum 64 px tall, `z-index: 40`.
- **Hero:** flat, edge-to-edge on the page canvas with no card container.
  Top padding `clamp(48px, 5.6vw, 80px)` (48 px mobile), a 28 px bottom margin
  (20 px mobile) so the page canvas shows before the first section card, then
  straight into three KPI cards, the notice and the provenance row.
- **Section cards:** stacked with 28 px gap (20 px mobile), internal padding
  `clamp(26px, 3.4vw, 52px)`, separated from each other by the page canvas —
  never nested inside another `.card`.
- **Grids** use `minmax(0, 1fr)` tracks so charts, tables, and long values can
  shrink without forcing horizontal page scroll:
  - KPI cards: 3 columns → 1 column ≤ 980 px, 20 px gap (16 px mobile).
  - Guide / strategy / family cards: `auto-fit, minmax(230–310px, 1fr)`, 20 px gap.
  - Figures: `auto-fit, minmax(360px, 1fr)` → single column ≤ 760 px.
  - Sensitivity (`.sens-grid`): always one column — the tornado chart spans the
    card width above the results table so its labels stay legible, and the
    table's cell padding tightens to 12 px to fit all seven columns at desktop
    width without scrolling.
  - Limits / compare panes: 2 columns → 1 column ≤ 980 px.
- **Breakpoints:** 1080 px (tighter nav links, tighter strategy grid), 980 px
  (compact two-row top bar + pill nav, stack KPI/compare/limits), 760 px
  (fluid card padding, single-column grids, tighter hero type), 560 px (hide
  secondary top-bar links, stack hero actions, single-column guide/strategy
  grids, smaller section titles).
- **Mobile rule:** the page must never scroll horizontally; wide content
  scrolls inside its own `.table-wrap` or `.chart-shell`.

---

## 5. Shape and elevation

| Token | Value | Use |
| --- | --- | --- |
| `--radius-xs` | 6 px | Inline code, tiny chips |
| `--radius-sm` | 10 px | Buttons, selects, nav links, tooltip, skip link |
| `--radius-md` | 14 px | Notices, disclosure rows, glossary items, tip strip, code blocks |
| `--radius-lg` | 22 px | KPI cards, generic large card token |
| local `16–18 px` | — | Nested tiles (`.guide-card`, `.strat-card`, `.fam-card`, `.limit-box`, `.chart-shell`, `.compare-pane`, `.pol-card`, `details`, `figure`, `.table-wrap`) |
| local `20–24 px` | — | Section `.card` (24 px; 20 px mobile) |
| `--radius-pill` | 999 px | Toggle pills, nav pills, back-to-top, zoom pills, lightbox close |

The radius hierarchy is concentric: a 24 px section card holds 18 px tiles,
which hold 10–14 px controls, which hold 6–8 px tags.

**Elevation:** surfaces are borderless; shadows separate them from the canvas.
`--shadow-xs` (buttons, meta pills, secondary CTA) → `--shadow-sm` (primary
CTA) → `--shadow` (section cards, KPI cards) → `--shadow-hover` (card hover,
back-to-top, skip link, lightbox close). Dark theme uses equivalent deep-black
shadows. **No glow, no coloured shadows, no gradients, no glass panels** in the
UI chrome; brand assets are flat cobalt.

- Section and KPI cards lift on hover from `--shadow` to `--shadow-hover` only;
  they never translate or scale.
- Nested tiles sit on `--card-2` inside a `--card` and stay flat (no shadow) —
  tone does the separation, not lines.
- Never add `border: 1px` to a default surface. If a boundary must be drawn
  (forced-colors mode, print, or an explicit optional variant), draw it with
  `--border` / CanvasText and document why.

---

## 6. Motion

- Durations: `--dur-fast` 140 ms (colour, background), `--dur` 200 ms (hover
  shadow, disclosure chevron, back-to-top, lightbox), 450 ms only for bar-fill
  growth and figure zoom.
- Easing: `--ease` `cubic-bezier(0.2, 0.7, 0.2, 1)`.
- Animate only `color`, `background-color`, `box-shadow`, `opacity`,
  `transform`. Never animate layout dimensions.
- `prefers-reduced-motion: reduce` collapses all durations to 0.01 ms, disables
  smooth scrolling, and removes the figure hover scale.

---

## 7. Components

### 7.1 Top bar (`.topbar`)

Full-width sticky rail with a translucent wash of `--bg` (82 %), 16 px blur +
1.35 saturation, and **no bottom hairline** (the wash alone separates it). It
falls back to solid `--bg` when `backdrop-filter` is unsupported. Three zones:
brand (30 px cobalt rounded tile, radius 9, 15 px white bolt, label 16 px at
650), section nav, and actions.

- Nav links: 14 px, weight 500, `--muted`, 8 × 12 px padding, radius 10 px.
  Hover = faint card wash + `--text`. Active = `--card` fill + `--text` weight
  600 + `--shadow-xs` (driven by scrollspy `.is-active` + `aria-current="true"`).
  At ≤ 1080 px links shrink to 12 px with 8 × 10 px padding.
- Actions: text links (GitHub, Report), theme toggle with CSS mask icon
  (moon ↔ sun via `aria-pressed`), and the primary CSV download with a download
  mask icon. All actions are ≥ 38 px tall, radius 10 px; non-primary buttons
  use `--card` fill + `--shadow-xs`; links are transparent and wash on hover.
- `dashboard.js` measures the bar with `ResizeObserver` into `--topbar-h`.
  Every anchor target (`main [id]`, `.card`, `.hero`) uses
  `scroll-margin-top: calc(var(--topbar-h) + 24px)` — never hard-code offsets.
- **Compact ≤ 980 px:** two rows — brand + actions on top (padding 24 px, then
  16 px at ≤ 760), horizontal-scrollable pill nav below (36 px tall, 12 px
  text, `--card` fill, active pill `--accent-soft` + `--accent-ink`, right-edge
  fade mask). Secondary links (GitHub, Report) hide at ≤ 560 px.
- **Tablet 981–1024 px:** the desktop rail still fits on one row; do not raise
  the compact breakpoint without re-measuring the bar.

### 7.2 Buttons and links

| Kind | Style | Size | Class |
| --- | --- | --- | --- |
| Primary CTA | Cobalt fill, white text, `--shadow-sm` | 50 px min-height, 12 × 22 px, radius 10 | `.cta-primary` |
| Secondary CTA | `--card` fill, `--text`, no border, `--shadow-xs` | 50 px min-height, 12 × 22 px | `.cta-secondary` |
| Primary button | Cobalt fill, white text, `--shadow-xs` | 42 px (44 px on mobile) | `button.primary` |
| Default control | `--card-2` fill, no border, radius 10 | 42 px (44 px on mobile) | `button`, `select` |
| Ghost / link | Transparent, `--muted`, radius 10 | 38 px in top bar / 42 px in cards | `.btn-link` |
| Toggle pill | `--card-2` fill, no border, pill radius | 38 px (40 px legend on mobile) | `.pill-btn`, `.legend-item` |
| Active pill | `--text` fill, `--bg` text | — | `.pill-btn.active` |
| Compare active | `--good-soft` fill, `--good` text, inset green ring | — | `button.compare-active` |

- One primary action per viewport region. The hero has exactly one
  `.cta-primary`; the top bar has one `button.primary` (CSV).
- Hover raises controls by tone (`--card-2` → `--card-3`) or shadow
  (`--shadow-xs` → `--shadow-sm`); nothing gains an outline.
- Icons are inline CSS mask spans (`.btn-ico.ico-*`, `aria-hidden="true"`) or
  `::before` masks on buttons — never emoji, never icon fonts.
- Text links in prose: `--accent-ink`, 1 px underline at 38 % opacity, offset 3 px.

### 7.3 Hero (`.hero`, `.hero-box`)

Anatomy, top to bottom:

1. **Eyebrow** — uppercase 12 px, 600, `.09em` tracking, `--accent-ink`, leading
   7 px accent dot; states what the benchmark is (wraps to two lines on phones
   with the dot aligned to line one).
2. **H1** — the question the page answers; 40–64 px, weight 660, line-height
   1.04, tracking −0.045em, max 1000 px wide, solid `--text`.
3. **Lead** — one sentence at 18 px: what is compared, how many scenarios, on
   what observed data; `max-width: 62ch`; links the dataset.
4. **Summary line (`.tldr-bar`)** — micro-label "In short" (12 px uppercase
   `--subtle`) plus a `.tldr-facts` group of three inline facts at 14 px, each
   with an 8 px semantic dot (`--good`, `--warn`, `--accent`), separated by
   28 px column gaps. No chips, no fills, no boxes. The facts wrap as their own
   group so a second row stays aligned after the label (desktop), then stack
   vertically ≤ 760 px.
5. **Actions (`.hero-actions`)** — primary "Explore an Outage →" and secondary
   "Inspect Failure Case"; 12 px gap, side by side desktop, stretched and
   stacked ≤ 560 px, 44 px clearance to the KPI row.
6. **KPI row (`.kpi-grid`)** — three cards described below.
7. **Scope notice (`.banner`)** — amber fill + 3 px left rule, no full outline.
8. **Provenance disclosure (`.prov-details`)** — a single `border-top` rule
   `<details>` containing meta pills, note, and the three "how it works" steps.

Keep this order. Nothing decorative belongs in the first viewport.

### 7.4 KPI card (`.kpi-card`)

The headline sheets of the hero — `--card` fill, **no border**, radius 22 px,
26/26/24 px padding, `--shadow`, lifting to `--shadow-hover` on hover.

- `.kpi-top`: label (14 px, 600, `--muted`, max 2 lines) on the left; a
  `.badge` result tag (`Confirmed · ≥25 BDT`, `Honest Finding`,
  `N / 135 runs affected`) on the right, top-aligned.
- `.kpi-val`: `clamp(2.25rem, 1.7rem + 1.6vw, 3rem)` (36–48 px), weight 700,
  line-height 1.05, tracking −0.045em, tabular, margin 16 px / 12 px.
  Semantic colour is applied through `.val-good / .val-warn / .val-bad`
  reflecting the metric's direction, not optimism.
- `.kpi-unit`: 14 px, weight 500, `--subtle`, baseline-aligned beside the value.
- `.kpi-sub`: 14 px / 1.6, `--muted`, bold key numbers in `--text`.
- ≤ 760 px: 22/20/20 px padding; single column ≤ 980 px.

Do not add charts, sparklines, icons, borders, or extra badges to KPI cards.

### 7.5 Section card (`.card` + `.sec-head`)

- `.card`: `--card` fill, **no border**, radius 24 px, `clamp(26px, 3.4vw, 52px)`
  padding, `--shadow`, 28 px bottom margin, `content-visibility: auto` with
  `contain-intrinsic-size: auto 620px` for below-the-fold sections. ≤ 760 px:
  radius 20 px, 24/18/22 px padding, 20 px margin.
- `.sec-head`: flex row with title block (`h2` + `.sec-desc`, `flex: 1 1 440px`)
  and an `.ev-tag` evidence tag on the right, 30 px bottom margin, no divider
  rule. ≤ 760 px margin-bottom 22 px.
- `.sec-head h2`: `--text-2xl` (28–38 px), weight 650, line-height 1.14,
  tracking −0.035em, balance-wrapped, 10 px bottom margin (26 px at ≤ 560 px).
- `.ev-tag`: monospace 12 px, `--card-2` fill, no border, radius 8 px,
  6 × 11 px padding, `--subtle`. Wraps normally on phones.
- `.sec-desc`: 16 px / 1.65, `--muted`, max 70ch, margin 0.
- Every top-level section has exactly one `h2` inside `.sec-head`. Sub-heads use
  `.subhead` (20 px, 40/12 px margins) or `.subhead-sm` (18 px, 30/10 px).

### 7.6 Nested cards

Use the same recipe everywhere: `--card-2` fill, **no border**, **no shadow**,
16–18 px radius, weight-650 title, 14 px muted body. Tone alone separates them
from the white section card.

| Component | Padding | Notes |
| --- | --- | --- |
| `.guide-card` | 24 px 22 px 22 px, radius 18 px | `.guide-pick` micro-label (semantic ink + 7 px dot), `h3` 18 px, body 14 px / 1.65. `.guide-pick` text uses full semantic ink, never a low-opacity mix. |
| `.strat-card` | 22 px, radius 18 px, 6 px gap | Strategy dot + code, title 16 px, body 14 px / 1.6, `.strat-stats` separated by a 1 px 9 %-ink top rule. `.strat-featured` / `.strat-oracle` tint the fill (`color-mix` 55–60 % with `--card-2`). |
| `.fam-card` | 20 px 20 px 18 px, radius 18 px | Failure-family title + count badge, 12 px description, `.bar-row` (label / track / value) with an 8 px pill track. |
| `.limit-box` | 22 px, radius 18 px | "What this shows / does not claim" two-up card inside `.limits`. Strong 16 px ink heading; green/red only in the title via semantic class. |
| `.pol-card` | 18 px 18 px 16 px, radius 16 px | A `<button>`; default `--card-2`, hover `--card-3`; active = `--card` fill + 2 px accent ring (`box-shadow: 0 0 0 2px var(--accent)`) + accent state label. `.big` value 24 px. |
| `.gloss-item` | 16 px 18 px, radius 14 px | Definition cell; term bold block in `--text`, 3 px gap. |
| `.how-step` | 18 px, radius 14 px | Number bubble 26 px `--accent-soft` (accent-ink 12 px), 14 px title, 14 px / 1.6 body. |

### 7.7 Notices, callouts, and disclosure

- **`.banner`** — scope/metric notices: `--banner-bg` fill, **no outline**, 3 px
  `--warn` left rule, radius 14 px, 14 × 18 px padding, 14 px / 1.65 body in
  `--banner-text`, 16 px bottom margin. Links inside inherit colour and are
  600 weight.
- **`.caveat-box`** — the same recipe placed inside a section (e.g., honesty
  notes under the decision guide), 16 × 20 px padding, 20 px top margin.
- **`.formula-box`** — cost/objective definition: `--card-2` fill, 3 px
  `--accent` left rule, radius 14 px, 20 × 22 px padding, 14 px / 1.7 body,
  bullet list with 20 px indent. Use accent, not amber: it is a definition,
  not a warning.
- **`.winner-banner`** — compare-mode status strip: `--card-2` fill, no outline,
  3 px left rule coloured by winner (`.p1b` amber, `.p3` green, default accent),
  radius 14 px, 14 × 20 px padding, 14 px / 1.55.
- **`details` / `summary`** (FAQ, repro blocks, provenance):
  `--card-2` fill, radius 14 px, no border, 10 px bottom margin; hover lifts
  the fill to `--card-3`; 50 px minimum summary height (15 × 20 px padding),
  14 px weight-550 label, chevron drawn with a rotated 8 px border and flipped
  to −135° when open. An **open** summary gets a 1 px `--border-soft` divider;
  content is 14 px / 1.7 `--muted` with 14 × 20 × 16 px padding. No outlines
  when closed.
- **`.prov-details`** — the one exception in the hero: transparent fill, no
  radius, a single 1 px `--border-soft` top rule, 48 px summary; the open
  summary drops the divider and the note/pills sit below with 16 px top
  margin.
- **`.meta-pill`** — `--card` fill, no border, radius 8 px, 5 × 11 px,
  monospace 12 px `--muted`.
- **`.demo-tip`** — must stay `display: block` with an absolutely positioned
  8 px accent dot at `left: 19px / top: 23px` (24 px on mobile) and `40px`
  left padding so inline runs wrap naturally on phones. Never make it a flex
  container.

### 7.8 Explorer controls and charts

- `.controls`: flex-wrap row, 10 px gap, 16 px bottom margin; `select` grows
  (`flex: 1 1 300px; min-width: 0`), `#compareToggleBtn` stays natural width
  (`flex: 0 1 auto`), Reset follows. Selects show the custom chevron from
  `--select-chevron` with 38 px right padding. ≤ 760 px: controls are 44 px
  tall and the select takes a full row.
- `.pill-btn`: 38 px pill, `--card-2` fill; active is `--text` fill with
  page-coloured text.
- `.demo-tip`: full-width `--card-2` strip, radius 14 px.
- `.metrics-strip`: `--card-2` strip, radius 14 px, 16 × 20 px, 14 px / 1.6;
  key numbers in 600, `.soc-chip` pills on `--card` (radius 8 px, 4 × 11 px,
  12 px, weight 550, `--muted`) for each pre-outage battery level.
- `.chart-shell`: `--chart-bg` well, no border, radius 18 px, 18/18/14 px
  padding, horizontal scroll on touch, `touch-action: pan-x pan-y`, overscroll
  contained. The SVG uses `viewBox="0 0 1000 390"`, `min-width: 520px`, max
  height 440 px. ≤ 560 px: radius 14 px, 12/10/8 px padding.
- `.compare-grid`: two equal `minmax(0, 1fr)` panes, 20 px gap. Each
  `.compare-pane` is a `--card-2` tile, radius 18 px, 16/14/10 px padding,
  with a flex header (14 px, tabular) and a transparent, padding-4 inner
  `.chart-shell` (radius 0).
- `.tooltip`: fixed, dark (`--tooltip-bg` `#141922` light / `#1a202b` dark),
  `--tooltip-fg` text in **both** themes, 12 px / 1.55, radius 10 px, 11 × 14 px
  padding, 236–320 px wide, tabular numbers, 1 px `rgba(255,255,255,.14)` title
  divider. JavaScript supplies the accent colours inside it.
- `.legend-bar`: wrap row of six text buttons with swatches (`.legend-item`,
  `aria-pressed` reflects visibility), 14 px weight 550, `--text`, 38 px tall
  (40 px on mobile), radius 10 px, transparent by default, `--card-2` on hover;
  **no pill outlines**. Off state = 45 % opacity + line-through. Swatches:
  18 × 4 px line (hatched outage band 12 px tall, dotted demand, solid grid,
  dashed diesel, 12 px unmet bar, SOC line).
- `.chart-live`: polite live region beneath the chart, 14 px `--muted`,
  `min-height: 1.3em` to avoid layout shift while scrubbing.

### 7.9 Tables

- Wrap every table in `.table-wrap` (`role="region"`, `tabindex="0"`,
  `aria-label`, horizontal scroll, radius 16 px, **no border**, `--card` fill).
- `th`: 12 px uppercase, 0.06em tracking, 600, `--subtle`, `--card-2` fill.
  `td`: 14 px, 13 × 16 px, 1 px `--border-soft` bottom rule (a meaningful row
  divider). First column is sticky with `--sticky-shadow`; the header cell sits
  above it (`z-index: 2 / 3`).
- Numeric columns add `.num` (tabular lining numerals).
- Row semantics: `.row-highlight` (green tint) = recommended / featured policy,
  `.row-oracle` (violet tint) = hindsight lower bound, `.row-subtotal`
  (`--card-2`, 600), `.row-total` (`--accent-soft`, 650, 2 px accent top rule).
  Tints apply to the whole row and repeat on the sticky first cell.
- `.sub-code` = monospace 12 px `--subtle` line under a row label; inside
  `.row-total` both `.sub-code` and `.unit` step up to `--muted` for contrast.
- `.scroll-hint` appears above the wrapper when `has-overflow` is set, and is
  always visible ≤ 760 px. Never hide overflowing columns.

### 7.10 Badges and tags

| Class | Surface / ink | Meaning |
| --- | --- | --- |
| `.badge-neutral` | `--card-3` / `--muted` | Neutral fact, family count |
| `.badge-good` | `--good-soft` / `--good` | Confirmed improvement |
| `.badge-warn` | `--warn-soft` / `--warn` | Mixed or honest-null finding |
| `.badge-accent` | `--accent-soft` / `--accent-ink` | Info, policy code |
| `.badge-bound` | `--accent-2-soft` / `--accent-2` | Lower bound / oracle |
| `.badge-engineering_assumption` | `--badge-eng-*` | Evidence category |
| `.badge-scenario_parameter` | `--badge-scn-*` | Evidence category |
| `.badge-derived_feature` | `--badge-der-*` | Evidence category |

Badges are soft tags: 4 × 9 px padding, 8 px radius, 12 px, weight 600, nowrap,
no border, no outline. Max one badge per KPI label row; never use a badge for
decoration or counts of nothing.

### 7.11 Figures and lightbox

- `figure`: `--card-2` inset tile (not a white card), **no border**, no shadow,
  radius 18 px, 12 px padding, 20 px grid gap; hover shifts the fill toward
  `--card-3`. The image sits inside `.fig-zoom` (`<button>`) with a `#ffffff`
  sheet and 14 px radius so baked-white charts read as paper in both themes; a
  "Zoom" dark pill fades in on hover/focus; image scales to 1.008.
- `figcaption`: 14 px / 1.6 `--muted`, 12 px top margin, 6–8 px side padding;
  `.fig-ev` monospace 12 px `--subtle` follows the caption.
- `.lightbox`: full-screen `rgba(8,10,14,.86)` scrim with 8 px blur, image on a
  10 px-padded white sheet, radius 14 px, `max-height: 86vh`; 160 ms fade +
  subtle pop. Close button (`.lightbox-close`) is always visible top-right,
  42 px (44 px mobile) white pill, radius pill. JS handles focus trap, `inert`
  on the page, Escape, and focus return to the triggering `.fig-zoom`.

### 7.12 Back-to-top and footer

- `.back-to-top`: fixed 24 px from bottom/right (14 px mobile), `--text` pill
  with page-coloured text, 42 px min-height (44 px mobile), 9 × 16 px padding,
  `--shadow-hover`; appears with fade + 8 px rise after scrolling past the
  hero. One mask icon + "Top" label.
- `footer`: centred, 14 px / 2, `--subtle`, **no top rule**, 36/24/56 px
  padding (28/16/40 px mobile), inline links `--muted` at 6 × 7 px padding
  (8 × 8 px mobile), hover `--accent-ink` + underline. Keep it to one sentence
  plus required links.

---

## 8. Content and voice

- **Headline:** a real question or noun phrase ("Which Strategy Should a Shop
  Actually Pick?"), sentence case, no exclamation marks.
- **Section descriptions:** one or two sentences that say what the section
  answers and what evidence backs it. Start with the verb or the subject, not
  "This section…".
- **Labels:** short noun phrases, sentence case (`Average total objective`,
  `Backup strategy`). Micro-labels / eyebrows may be uppercase.
- **Numbers:** always carry units (`BDT`, `kWh / run`, `%`, `runs`) and state
  the direction when a sign could confuse (`negative = P3 lower`). Use a real
  minus sign `−` in prose and headings, ASCII `-` where the build/tests expect
  it inside generated values.
- **Honesty over hype:** "Honest Finding", "on mean", "not verified real-world
  savings" are deliberate. Never soften a null result or hide a caveat below
  the fold; the scope notice stays in the hero.
- **Evidence vocabulary:** `observed source data`, `derived feature`,
  `engineering assumption`, `scenario parameter`, `simulation result`. Every
  quantitative claim carries one.
- **Microcopy for actions:** verb-first and specific ("Explore an Outage",
  "Compare: Tuned Rule (P1b) vs. Uncertainty-Aware Planner (P3)"), no "Click
  here" and no exclamation marks.

---

## 9. Accessibility contract

- Skip link is the first focusable element; `<main id="main">` is the single
  main landmark; sections use `aria-labelledby` on their headings.
- Colour is never the only channel: outcomes also carry text tags ("Confirmed",
  "Honest Finding") and signs; chart series are distinguished by dash pattern,
  hatch, and legend labels, not colour alone.
- Focus: visible 2 px `--focus` outline with 2 px offset on every interactive
  element. Do not remove outlines without a replacement.
- Keyboard: charts are focusable (`tabindex="0"`, `role="img"`, arrow keys
  scrub hours); tables scroll inside `role="region" tabindex="0"` wrappers with
  an `aria-label`; lightbox traps focus and closes on Escape.
- Live regions: `#chartLiveReadout`, `#compareWinnerBanner` (`role="status"`)
  stay polite; don't add `aria-live` to large containers.
- Touch targets: ≥ 36 px top-bar nav pills, ≥ 38 px top-bar buttons,
  ≥ 44 px hero CTAs / controls / back-to-top / lightbox close, ≥ 40 px legend
  pills on mobile.
- `<details>` is used for secondary depth; all critical findings remain visible
  without expanding anything.
- Reduced motion, forced-colors, and print styles are part of the system:
  forced-colors drops shadows and restores 1 px `CanvasText` boundaries on
  every card tile so borderless surfaces remain distinguishable; print strips
  chrome and re-draws light borders.

---

## 10. Do / Don't

| Do | Don't |
| --- | --- |
| Separate surfaces with tone (`--bg` → `--card` → `--card-2`) + soft shadow | Put 1 px borders on cards, tiles, controls, or chips |
| Use `--border-soft` only for meaningful dividers (table rows, open disclosure, provenance) | Draw decorative rules under every section header or around every box |
| Let type carry hierarchy: 40–64 px hero, 28–38 px section titles, 14 px data | Flatten everything to 14–16 px or let the hero question sit at 32 px |
| Reserve cobalt for actions, links, focus, active state | Use accent colour as a section background or text highlight |
| Use green/amber/red/violet only where the value has that meaning | Colour a strategy green because it is "our" method |
| Keep elevation to `--shadow-xs` / `--shadow` / `--shadow-hover` | Add glows, coloured shadows, gradients, or glass panels |
| Make KPI numbers the largest data on the page (36–48 px tabular) | Bury headline numbers at body size or add icons/sparklines to KPI cards |
| Keep hero first view to text, facts, actions, KPIs, notice | Add illustrations, animated backgrounds, or more CTAs |
| Write section descriptions in plain, evidence-first sentences | Use marketing superlatives or exclamation marks |
| Test both themes with axe and check 390 px / 768 px / 1440 px | Assume a token looks right in dark mode without checking |
| Add new tokens at the top of `dashboard.css` + this document | Hard-code hex values or one-off spacing inside components |

---

## 11. Implementation map

| Layer | File | Notes |
| --- | --- | --- |
| Tokens + components | `src/dashboard/assets/dashboard.css` | Sections 1–16: tokens, base, icons, top bar, layout/buttons, hero, cards, guide/strategy, explorer, formula/family, tables, repro/badges, figures/lightbox, limits/footer, responsive, reduced-motion/forced-colors/print |
| Markup | `src/dashboard/assets/template.html` | Placeholders are `$name` (Python `string.Template`) |
| Generated markup | `src/dashboard/tables.py` | Feature cards, strategy guide, tables, addendum figures |
| Behaviour | `src/dashboard/assets/dashboard.js` | Reads chart palette via `getComputedStyle`, sets `--topbar-h`, scrollspy, compare mode, tooltips, lightbox |
| Build | `src/dashboard/build.py` | Hashes CSS/JS, inlines font into offline file, fixes LF endings, builds flat brand assets |
| Theme bootstrap | `src/dashboard/assets/theme-init.js` | Applies saved `gf-theme` before first paint; default light |
| Visual gallery | `docs/styleguide.html` (generated by `src/build_styleguide.py`) | Reuses the real stylesheet + base64 font |
| Audits | `tests/test_dashboard.py`, `audit/probe_v3.js` | Budgets, reproducibility, axe light/dark, mobile overflow, CTA clearance |

### Change checklist

1. Change tokens once in `dashboard.css` section 1; mirror light/dark values.
2. Update the affected component section and any matching markup/JS.
3. Update this document (token table + component note) and regenerate the
   styleguide (`python src/build_styleguide.py`).
4. Rebuild (`python src/build_dashboard.py`) and run:
   ```powershell
   python -m pytest -q
   ruff check .
   ruff format --check .
   node --check src/dashboard/assets/dashboard.js
   node audit/probe_v3.js   # axe light/dark, overflow, interactions, screenshots
   ```
5. Confirm budgets stay inside limits (web HTML < 120 KB raw / < 35 KB gz,
   offline < 950 KB, figures < 450 KB WebP) and that both themes keep 0 axe
   violations.

### Guard-rails specific to this repository

- Do not remove `class="hidden"` toggling, `aria-pressed` defaults, IDs used by
  `dashboard.js`, or the six legend buttons — tests and behaviour depend on them.
- Do not turn `.demo-tip` into a flex container.
- Do not add third-party fonts, CDNs, or inline scripts/handlers (strict CSP:
  `script-src 'self'`, `font-src 'self'`).
- The offline page inlines the font as a data URI and must stay under 950 KB;
  add bytes to CSS or fonts deliberately.
- Chart images are baked with white backgrounds: `.fig-zoom` stays `#ffffff`
  in both themes and the lightbox sheet stays white.
- `theme-color` metas follow the canvas: `#f2f4f7` light / `#08090c` dark.
