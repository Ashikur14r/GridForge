(function () {
  "use strict";

  const bootEl = document.getElementById("gf-bootstrap");
  if (!bootEl) return;
  const BOOT = JSON.parse(bootEl.textContent);

  let TIMELINES = BOOT.timelines || null;
  const FAMILIES = BOOT.families || [];
  const STRATEGIES = BOOT.strategies || {};
  const SUMMARY_CSV = BOOT.summaryCsv || "";
  const BASELINE_NAME = BOOT.baselineName || "P1b_tuned_30";
  const INIT_SOC_PCT = Number(BOOT.initSocPct || 70);

  let activePolicy = "P3_stoch_mpc";
  let compareMode = false;
  let lastFocus = null;
  let focusedHourIdx = 0;
  const visibleSeries = {
    outage: true,
    total: true,
    grid: true,
    gen: true,
    unmet: true,
    soc: true,
  };

  function stratName(id) {
    return STRATEGIES[id] && STRATEGIES[id].name ? STRATEGIES[id].name : id;
  }
  function stratCode(id) {
    return STRATEGIES[id] && STRATEGIES[id].code ? STRATEGIES[id].code : id;
  }

  function themePalette() {
    const cs = getComputedStyle(document.documentElement);
    const get = (name, fallback) => cs.getPropertyValue(name).trim() || fallback;
    return {
      gridColor: get("--c-gridline", "#e2e8f0"),
      axisText: get("--c-axis-text", "#334155"),
      titleText: get("--c-chart-title", "#0f172a"),
      gridCol: get("--c-grid", "#0369a1"),
      genCol: get("--c-gen", "#b45309"),
      socCol: get("--c-soc", "#0f766e"),
      loadCol: get("--c-load", "#475569"),
      unmetCol: get("--c-unmet", "#dc2626"),
      outageBg: get("--c-outage-bg", "rgba(220,38,38,0.09)"),
      outageStroke: get("--c-outage-stroke", "rgba(185,28,28,0.34)"),
      socFill: get("--c-soc-fill", "rgba(15,118,110,0.12)"),
      socDotStroke: get("--c-soc-dot-stroke", "#ffffff"),
    };
  }

  function applyTheme(t) {
    const theme = t === "dark" ? "dark" : "light";
    document.documentElement.setAttribute("data-theme", theme);
    const btn = document.getElementById("themeBtn");
    if (btn) {
      btn.textContent = theme === "light" ? "Dark" : "Light";
      btn.title = theme === "light" ? "Switch to dark theme" : "Switch to light theme";
      btn.setAttribute("aria-pressed", String(theme === "dark"));
    }
    if (TIMELINES) {
      renderTimeline();
      renderFamilies();
    }
  }

  function toggleTheme() {
    const cur = document.documentElement.getAttribute("data-theme") === "dark" ? "dark" : "light";
    const next = cur === "light" ? "dark" : "light";
    try {
      localStorage.setItem("gf-theme", next);
    } catch (_err) {
      /* ignore storage errors */
    }
    applyTheme(next);
  }

  function downloadSummaryCsv() {
    const blob = new Blob([SUMMARY_CSV], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "gridforge_summary_metrics.csv";
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(() => URL.revokeObjectURL(url), 4000);
  }

  function setPageInert(flag) {
    ["nav", "main", "footer"].forEach((sel) => {
      const el = document.querySelector(sel);
      if (el) el.inert = flag;
    });
  }

  function openLightbox(triggerBtn) {
    const img = triggerBtn ? triggerBtn.querySelector("img") : null;
    if (!img) return;
    lastFocus = triggerBtn;
    const lb = document.getElementById("lightbox");
    const lbImg = document.getElementById("lightboxImg");
    lbImg.src = img.src;
    lbImg.alt = img.alt || "Zoomed chart preview";
    lb.classList.add("open");
    lb.setAttribute("aria-hidden", "false");
    setPageInert(true);
    const closeBtn = lb.querySelector(".lightbox-close");
    if (closeBtn) closeBtn.focus();
  }

  function closeLightbox() {
    const lb = document.getElementById("lightbox");
    if (!lb || !lb.classList.contains("open")) return;
    lb.classList.remove("open");
    lb.setAttribute("aria-hidden", "true");
    setPageInert(false);
    if (lastFocus && typeof lastFocus.focus === "function") {
      lastFocus.focus();
    }
    lastFocus = null;
  }

  function filterAssumptions(cat, btn) {
    document.querySelectorAll("#catFilters .pill-btn").forEach((b) => b.classList.remove("active"));
    if (btn) btn.classList.add("active");
    document.querySelectorAll("#assumptionsTable tbody tr").forEach((tr) => {
      tr.style.display = cat === "all" || tr.dataset.cat === cat ? "" : "none";
    });
    updateScrollHints();
  }

  function toggleSeries(key) {
    visibleSeries[key] = !visibleSeries[key];
    const el = document.querySelector(`.legend-item[data-series="${key}"]`);
    if (el) {
      el.classList.toggle("off", !visibleSeries[key]);
      el.setAttribute("aria-pressed", String(visibleSeries[key]));
    }
    if (TIMELINES) renderTimeline();
  }

  function selectPolicy(name) {
    activePolicy = name;
    if (compareMode) {
      compareMode = false;
      updateCompareBtn();
    }
    if (TIMELINES) renderTimeline();
  }

  function updateCompareBtn() {
    const btn = document.getElementById("compareToggleBtn");
    if (!btn) return;
    btn.classList.toggle("compare-active", compareMode);
    btn.setAttribute("aria-pressed", String(compareMode));
    btn.textContent = compareMode
      ? "Comparing Side-by-Side (P1b vs. P3) — Click for Single View"
      : "Compare: Tuned Rule (P1b) vs. Uncertainty-Aware Planner (P3)";
  }

  function toggleCompare() {
    compareMode = !compareMode;
    updateCompareBtn();
    if (TIMELINES) renderTimeline();
  }

  function openFailureComparison() {
    const sel = document.getElementById("scenarioSelect");
    if (sel) sel.value = "p3_failure_case";
    compareMode = true;
    updateCompareBtn();
    if (TIMELINES) renderTimeline();
    const target = document.getElementById("explorer");
    if (target) target.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function resetExplorer() {
    const sel = document.getElementById("scenarioSelect");
    if (sel) sel.value = "example_high_stress";
    activePolicy = "P3_stoch_mpc";
    compareMode = false;
    focusedHourIdx = 0;
    updateCompareBtn();
    Object.keys(visibleSeries).forEach((k) => {
      visibleSeries[k] = true;
      const el = document.querySelector(`.legend-item[data-series="${k}"]`);
      if (el) {
        el.classList.remove("off");
        el.setAttribute("aria-pressed", "true");
      }
    });
    hideTip();
    if (TIMELINES) renderTimeline();
  }

  function computePreOutageSocs(sc, p) {
    const out = [];
    for (let t = 0; t < sc.grid_available.length; t++) {
      if (!sc.grid_available[t] && (t === 0 || sc.grid_available[t - 1])) {
        const day = Math.floor(t / 24) + 1;
        const hod = String(sc.hour_of_day[t]).padStart(2, "0") + ":00";
        const soc = t === 0 ? INIT_SOC_PCT : p.soc_end_pct[t - 1];
        out.push(`D${day} ${hod} → ${soc.toFixed(0)}%`);
      }
    }
    return out;
  }

  function formatHourReadout(sc, idx, policyNames) {
    const dayNum = Math.floor(idx / 24) + 1;
    const hod = String(sc.hour_of_day[idx]).padStart(2, "0") + ":00";
    const status = sc.grid_available[idx] ? "Grid ON" : "GRID OUTAGE";
    const chunks = [`Day ${dayNum} ${hod} (${status}, load ${sc.total_load_kw[idx].toFixed(2)} kW)`];
    policyNames.forEach((pn) => {
      const pd = sc.policies[pn];
      if (!pd) return;
      const unmet = pd.unserved_crit_kwh[idx] + pd.unserved_nc_kwh[idx];
      chunks.push(
        `${stratCode(pn)}: grid ${pd.grid_import_kw[idx].toFixed(2)} kW, diesel ${pd.gen_power_kw[idx].toFixed(2)} kW, SOC ${pd.soc_end_pct[idx].toFixed(1)}%, unmet ${unmet.toFixed(3)} kWh`
      );
    });
    return chunks.join(" · ");
  }

  function drawSvgInto(svgEl, sc, policyName, p, maxPowOverride) {
    const T = sc.grid_available.length;
    const pal = themePalette();
    const hatchId = `outageHatch_${svgEl.id || "main"}`;
    const outageHrs = sc.grid_available.filter((v) => !v).length;

    svgEl.setAttribute(
      "aria-label",
      `Three-day power timeline for ${stratName(policyName)}. ${outageHrs} outage hours. Total objective ${p.total_objective_bdt.toFixed(0)} BDT. Use Left and Right arrow keys to inspect hours.`
    );

    const W = 1000,
      padL = 58,
      padR = 26;
    const plotW = W - padL - padR;
    const topY0 = 28,
      topH = 186;
    const botY0 = 252,
      botH = 106;

    const xOf = (i) => padL + (i / T) * plotW;
    const maxPow =
      maxPowOverride ||
      Math.max(8, Math.ceil(Math.max(...sc.total_load_kw, ...p.grid_import_kw) + 1));
    const yPow = (v) => topY0 + topH - (Math.min(Math.max(v, 0), maxPow) / maxPow) * topH;
    const ySoc = (v) => botY0 + botH - (Math.min(Math.max(v, 0), 100) / 100) * botH;

    const parts = [];
    parts.push(
      `<defs><pattern id="${hatchId}" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="8" height="8" fill="${pal.outageBg}" /><line x1="0" y1="0" x2="0" y2="8" stroke="${pal.outageStroke}" stroke-width="2" /></pattern></defs>`
    );
    parts.push(
      `<text x="${padL}" y="18" fill="${pal.titleText}" font-size="12" font-weight="700">Power Supply &amp; Shop Demand (kW)</text>`
    );
    parts.push(
      `<text x="${padL}" y="242" fill="${pal.titleText}" font-size="12" font-weight="700">Battery State of Charge (%)</text>`
    );

    if (visibleSeries.outage) {
      for (let i = 0; i < T; i++) {
        if (!sc.grid_available[i]) {
          const x = xOf(i),
            w = plotW / T;
          parts.push(`<rect x="${x}" y="${topY0}" width="${w}" height="${topH}" fill="url(#${hatchId})" />`);
          parts.push(`<rect x="${x}" y="${botY0}" width="${w}" height="${botH}" fill="url(#${hatchId})" />`);
        }
      }
    }
    for (let g = 0; g <= maxPow; g += 2) {
      const y = yPow(g);
      parts.push(`<line x1="${padL}" y1="${y}" x2="${W - padR}" y2="${y}" stroke="${pal.gridColor}" />`);
      parts.push(
        `<text x="${padL - 8}" y="${y + 4}" fill="${pal.axisText}" font-size="11" text-anchor="end">${g} kW</text>`
      );
    }
    for (const s of [0, 20, 50, 90, 100]) {
      const y = ySoc(s);
      const dash = s === 20 || s === 90 ? 'stroke-dasharray="4,3"' : "";
      const col =
        s === 20 ? "rgba(220,38,38,0.68)" : s === 90 ? "rgba(5,150,105,0.68)" : pal.gridColor;
      parts.push(`<line x1="${padL}" y1="${y}" x2="${W - padR}" y2="${y}" stroke="${col}" ${dash} />`);
      parts.push(
        `<text x="${padL - 8}" y="${y + 4}" fill="${pal.axisText}" font-size="11" text-anchor="end">${s}%</text>`
      );
    }

    const stepPath = (arr, yFn) => {
      let d = "";
      for (let i = 0; i < T; i++) {
        const x1 = xOf(i),
          x2 = xOf(i + 1),
          y = yFn(arr[i]);
        d += (i === 0 ? `M ${x1} ${y}` : ` L ${x1} ${y}`) + ` L ${x2} ${y}`;
      }
      return d;
    };

    if (visibleSeries.total) {
      parts.push(
        `<path d="${stepPath(sc.total_load_kw, yPow)}" fill="none" stroke="${pal.loadCol}" stroke-width="1.6" stroke-dasharray="3,3" />`
      );
    }
    if (visibleSeries.grid) {
      parts.push(
        `<path d="${stepPath(p.grid_import_kw, yPow)}" fill="none" stroke="${pal.gridCol}" stroke-width="2.2" />`
      );
    }
    if (visibleSeries.gen) {
      parts.push(
        `<path d="${stepPath(p.gen_power_kw, yPow)}" fill="none" stroke="${pal.genCol}" stroke-width="2.6" stroke-dasharray="9,3" />`
      );
    }
    if (visibleSeries.unmet) {
      for (let i = 0; i < T; i++) {
        const u = p.unserved_crit_kwh[i] + p.unserved_nc_kwh[i];
        if (u > 1e-6) {
          const y = yPow(u);
          parts.push(
            `<rect x="${xOf(i) + 1}" y="${y}" width="${Math.max(2, plotW / T - 2)}" height="${yPow(0) - y}" fill="${pal.unmetCol}" stroke="#7f1d1d" stroke-width="0.6" />`
          );
        }
      }
    }

    if (visibleSeries.soc) {
      const socPts = p.soc_end_pct.map((v, i) => `${xOf(i + 0.5)},${ySoc(v)}`).join(" ");
      const areaPts = `${xOf(0.5)},${ySoc(0)} ${socPts} ${xOf(T - 0.5)},${ySoc(0)}`;
      parts.push(`<polygon points="${areaPts}" fill="${pal.socFill}" />`);
      parts.push(`<polyline points="${socPts}" fill="none" stroke="${pal.socCol}" stroke-width="2.6" />`);
      for (let i = 0; i < T; i += 6) {
        parts.push(
          `<circle cx="${xOf(i + 0.5)}" cy="${ySoc(p.soc_end_pct[i])}" r="3.2" fill="${pal.socCol}" stroke="${pal.socDotStroke}" stroke-width="1" />`
        );
      }
    }

    for (let i = 0; i <= T; i += 12) {
      const dayLbl =
        i === 0
          ? "Start (0h)"
          : i === 24
            ? "Day 2 (24h)"
            : i === 48
              ? "Day 3 (48h)"
              : i === 72
                ? "End (72h)"
                : `${i}h`;
      parts.push(
        `<text x="${xOf(i)}" y="378" fill="${pal.axisText}" font-size="11" text-anchor="middle">${dayLbl}</text>`
      );
    }
    parts.push(
      `<line class="hover-line" x1="-10" y1="${topY0}" x2="-10" y2="${botY0 + botH}" stroke="${pal.gridCol}" stroke-width="1.6" stroke-dasharray="3,2" style="display:none;" />`
    );
    svgEl.innerHTML = parts.join("");

    const activeSvgs = () =>
      compareMode
        ? [document.getElementById("compareSvgLeft"), document.getElementById("compareSvgRight")]
        : [svgEl];

    const moveLine = (idx) => {
      const cx = xOf(idx + 0.5);
      activeSvgs().forEach((el) => {
        if (!el) return;
        const ln = el.querySelector(".hover-line");
        if (ln) {
          ln.setAttribute("x1", cx);
          ln.setAttribute("x2", cx);
          ln.style.display = "block";
        }
      });
    };

    const bindHover = (clientX, clientY) => {
      const rect = svgEl.getBoundingClientRect();
      const relX = ((clientX - rect.left) / rect.width) * W;
      const idx = Math.floor(((relX - padL) / plotW) * T);
      if (idx < 0 || idx >= T) {
        hideTip();
        return;
      }
      focusedHourIdx = idx;
      const pNames = compareMode ? [BASELINE_NAME, "P3_stoch_mpc"] : [policyName];
      showTipAtHour(sc, idx, clientX, clientY, pNames);
      moveLine(idx);
      const readout = document.getElementById("chartLiveReadout");
      if (readout) readout.textContent = formatHourReadout(sc, idx, pNames);
    };

    svgEl.onmousemove = (evt) => bindHover(evt.clientX, evt.clientY);
    svgEl.onmouseleave = hideTip;
    svgEl.ontouchstart = (evt) => {
      if (evt.touches.length) bindHover(evt.touches[0].clientX, evt.touches[0].clientY);
    };
    svgEl.ontouchmove = (evt) => {
      if (evt.touches.length) bindHover(evt.touches[0].clientX, evt.touches[0].clientY);
    };
    svgEl.ontouchend = hideTip;

    svgEl.onkeydown = (evt) => {
      let next = focusedHourIdx;
      if (evt.key === "ArrowRight") next = Math.min(T - 1, focusedHourIdx + 1);
      else if (evt.key === "ArrowLeft") next = Math.max(0, focusedHourIdx - 1);
      else if (evt.key === "Home") next = 0;
      else if (evt.key === "End") next = T - 1;
      else return;
      evt.preventDefault();
      focusedHourIdx = next;
      const pNames = compareMode ? [BASELINE_NAME, "P3_stoch_mpc"] : [policyName];
      moveLine(next);
      const readout = document.getElementById("chartLiveReadout");
      if (readout) readout.textContent = formatHourReadout(sc, next, pNames);
    };
  }

  function showTipAtHour(sc, idx, clientX, clientY, policyNames) {
    const tip = document.getElementById("chartTooltip");
    if (!tip) return;
    const dayNum = Math.floor(idx / 24) + 1;
    const hod = String(sc.hour_of_day[idx]).padStart(2, "0") + ":00";
    const status = sc.grid_available[idx]
      ? '<span style="color:#6ee7b7">GRID ON</span>'
      : '<span style="color:#fca5a5">GRID OUTAGE</span>';
    let body = `<div class="tooltip-title">Day ${dayNum}, ${hod} · ${status} · Load ${sc.total_load_kw[idx].toFixed(2)} kW</div>`;
    policyNames.forEach((pn) => {
      const pd = sc.policies[pn];
      if (!pd) return;
      const unmet = pd.unserved_crit_kwh[idx] + pd.unserved_nc_kwh[idx];
      if (policyNames.length > 1) {
        body += `<div style="font-weight:700; color:#bae6fd; margin-top:4px; font-size:0.75rem;">${stratCode(pn)}</div>`;
      }
      body += `
        <div class="tooltip-row"><span>Grid / Diesel:</span><strong><span style="color:#38bdf8">${pd.grid_import_kw[idx].toFixed(2)}</span> / <span style="color:#fbbf24">${pd.gen_power_kw[idx].toFixed(2)} kW</span></strong></div>
        <div class="tooltip-row"><span>Battery SOC:</span><strong style="color:#6ee7b7">${pd.soc_end_pct[idx].toFixed(1)}%</strong></div>
        <div class="tooltip-row"><span>Unmet Load:</span><strong style="color:${unmet > 0 ? "#fca5a5" : "#cbd5e1"}">${unmet.toFixed(3)} kWh</strong></div>
      `;
    });
    tip.innerHTML = body;
    tip.style.display = "block";
    const leftPx = Math.min(window.innerWidth - 260, Math.max(10, clientX + 14));
    const topPx = Math.min(window.innerHeight - 210, Math.max(12, clientY - 12));
    tip.style.left = leftPx + "px";
    tip.style.top = topPx + "px";
  }

  function hideTip() {
    const tip = document.getElementById("chartTooltip");
    if (tip) tip.style.display = "none";
    document.querySelectorAll(".hover-line").forEach((ln) => {
      ln.style.display = "none";
    });
  }

  function renderTimeline() {
    if (!TIMELINES) return;
    const sel = document.getElementById("scenarioSelect");
    const scKey = sel ? sel.value : "example_high_stress";
    const sc = TIMELINES[scKey];
    if (!sc) return;
    if (!sc.policies[activePolicy]) activePolicy = Object.keys(sc.policies)[0];
    const outageHrs = sc.grid_available.filter((v) => !v).length;

    const singleWrap = document.getElementById("singleChartWrap");
    const compareWrap = document.getElementById("compareChartWrap");
    const winnerBanner = document.getElementById("compareWinnerBanner");
    const strip = document.getElementById("outageMetricsStrip");
    const readout = document.getElementById("chartLiveReadout");

    if (compareMode && sc.policies[BASELINE_NAME] && sc.policies.P3_stoch_mpc) {
      singleWrap.classList.add("hidden");
      compareWrap.classList.remove("hidden");
      const pL = sc.policies[BASELINE_NAME];
      const pR = sc.policies.P3_stoch_mpc;
      const sharedMax = Math.max(
        8,
        Math.ceil(Math.max(...sc.total_load_kw, ...pL.grid_import_kw, ...pR.grid_import_kw) + 1)
      );
      drawSvgInto(document.getElementById("compareSvgLeft"), sc, BASELINE_NAME, pL, sharedMax);
      drawSvgInto(document.getElementById("compareSvgRight"), sc, "P3_stoch_mpc", pR, sharedMax);

      const diff = pR.total_objective_bdt - pL.total_objective_bdt;
      const critDiff = pR.critical_ens_kwh - pL.critical_ens_kwh;
      const startsDiff = pR.gen_starts - pL.gen_starts;
      const hrsDiff = pR.gen_runtime_hours - pL.gen_runtime_hours;
      const p3Won = diff < -1e-6;
      const p1bWon = diff > 1e-6;
      const winLabel = p3Won
        ? `Winner on this scenario: Uncertainty-Aware Planner (P3) saves ${(-diff).toFixed(1)} BDT`
        : p1bWon
          ? `Winner on this scenario: Tuned Threshold Rule (P1b) saves ${diff.toFixed(1)} BDT`
          : "Tie on total objective";
      winnerBanner.className = "winner-banner " + (p3Won ? "p3" : p1bWon ? "p1b" : "");
      winnerBanner.style.display = "flex";
      winnerBanner.innerHTML =
        `<strong>${winLabel}</strong>` +
        `<span>Objective Δ (P3 − P1b): <strong>${diff >= 0 ? "+" : ""}${diff.toFixed(1)} BDT</strong> · ` +
        `Critical ENS Δ: <strong>${critDiff >= 0 ? "+" : ""}${critDiff.toFixed(3)} kWh</strong> · ` +
        `Gen Δ: <strong>${startsDiff >= 0 ? "+" : ""}${startsDiff} starts, ${hrsDiff >= 0 ? "+" : ""}${hrsDiff}h</strong></span>`;

      const socL = computePreOutageSocs(sc, pL)
        .slice(0, 6)
        .map((s) => `<span class="soc-chip">${s}</span>`)
        .join("");
      const socR = computePreOutageSocs(sc, pR)
        .slice(0, 6)
        .map((s) => `<span class="soc-chip">${s}</span>`)
        .join("");
      document.getElementById("compareHeadLeft").innerHTML =
        `<strong>${stratName(BASELINE_NAME)}</strong><span><strong>${pL.total_objective_bdt.toFixed(0)} BDT</strong> · ${pL.gen_starts} starts · ${pL.gen_runtime_hours}h · ${pL.critical_ens_kwh.toFixed(3)} kWh crit</span>`;
      document.getElementById("compareHeadRight").innerHTML =
        `<strong>${stratName("P3_stoch_mpc")}</strong><span><strong>${pR.total_objective_bdt.toFixed(0)} BDT</strong> · ${pR.gen_starts} starts · ${pR.gen_runtime_hours}h · ${pR.critical_ens_kwh.toFixed(3)} kWh crit</span>`;
      strip.innerHTML =
        `<span><strong>${outageHrs}h outages / 72h</strong></span>` +
        `<span><strong>P1b SOC before outages:</strong> ${socL || "None"}</span>` +
        `<span><strong>P3 SOC before outages:</strong> ${socR || "None"}</span>`;
      if (readout) {
        readout.textContent = formatHourReadout(sc, focusedHourIdx, [BASELINE_NAME, "P3_stoch_mpc"]);
      }
    } else {
      compareWrap.classList.add("hidden");
      winnerBanner.style.display = "none";
      singleWrap.classList.remove("hidden");
      const p = sc.policies[activePolicy];
      drawSvgInto(document.getElementById("timelineSvg"), sc, activePolicy, p, null);
      const socList = computePreOutageSocs(sc, p);
      const socHtml = socList.length
        ? socList.map((s) => `<span class="soc-chip">${s}</span>`).join("")
        : '<span class="soc-chip">No outage in this scenario</span>';
      strip.innerHTML =
        `<span><strong>${stratName(activePolicy)}</strong> · Total Objective: <strong>${p.total_objective_bdt.toFixed(0)} BDT</strong> · Gen: <strong>${p.gen_starts} starts · ${p.gen_runtime_hours}h · ${p.fuel_litres.toFixed(2)} L</strong> · ${outageHrs}h outages / 72h</span>` +
        `<span><strong>Battery charge right before each outage:</strong> ${socHtml}</span>`;
      if (readout) {
        readout.textContent = formatHourReadout(sc, focusedHourIdx, [activePolicy]);
      }
    }

    const cards = Object.entries(sc.policies)
      .map(([name, d]) => {
        const isAct =
          (!compareMode && name === activePolicy) ||
          (compareMode && (name === BASELINE_NAME || name === "P3_stoch_mpc"));
        const info = STRATEGIES[name] || { name, code: name };
        const badgeCls =
          name === "P4_oracle"
            ? "badge-bound"
            : name === "P3_stoch_mpc"
              ? "badge-accent"
              : "badge-neutral";
        const stateTxt = compareMode
          ? name === BASELINE_NAME || name === "P3_stoch_mpc"
            ? "● In Compare View (click for solo)"
            : "Click to inspect solo"
          : name === activePolicy
            ? "● Currently Viewing"
            : "Click to view";
        return `<button type="button" class="pol-card ${isAct ? "active" : ""}" data-policy="${name}" aria-pressed="${isAct}">
          <div style="display:flex; justify-content:space-between; align-items:center; gap:6px;">
            <strong style="font-size:0.84rem;">${info.name}</strong>
            <span class="badge ${badgeCls}">${info.code}</span>
          </div>
          <div class="big">${d.total_objective_bdt.toFixed(0)} BDT</div>
          <div class="kpi-sub">Gen: ${d.gen_starts} starts · ${d.gen_runtime_hours}h · Unmet Crit: ${d.critical_ens_kwh.toFixed(3)} kWh</div>
          <div class="pol-state">${stateTxt}</div>
        </button>`;
      })
      .join("");
    document.getElementById("policyCompareCards").innerHTML = cards;
  }

  function renderFamilies() {
    const grid = document.getElementById("familyGrid");
    if (!grid) return;
    const pal = themePalette();
    const isDark = document.documentElement.getAttribute("data-theme") === "dark";
    const polOrder = [
      [BASELINE_NAME, "Tuned Rule (P1b)", pal.genCol],
      ["P2_det_mpc", "1-Forecast (P2)", pal.gridCol],
      ["P3_stoch_mpc", "Uncertainty-Aware (P3)", isDark ? "#34d399" : "#047857"],
      ["P4_oracle", "P4 Floor (LB)", isDark ? "#a5b4fc" : "#4338ca"],
    ];
    grid.innerHTML = FAMILIES.map((f) => {
      const vals = polOrder.filter(([k]) => f.policies[k]).map(([k]) => f.policies[k].mean_obj);
      const maxV = Math.max(...vals);
      const minV = Math.min(...vals);
      const baseline = minV * 0.85;
      const span = Math.max(1, maxV - baseline);
      const bars = polOrder
        .filter(([pk]) => f.policies[pk])
        .map(([pk, lbl, col]) => {
          const v = f.policies[pk].mean_obj;
          const pct = Math.max(14, Math.min(100, ((v - baseline) / span) * 100));
          return `<div class="bar-row">
            <span style="color:var(--muted); font-weight:600;">${lbl}</span>
            <div class="bar-track" aria-hidden="true"><div class="bar-fill" style="width:${pct}%; background:${col};"></div></div>
            <span class="num" style="text-align:right; font-weight:700;">${v.toFixed(0)}</span>
          </div>`;
        })
        .join("");
      const baseObj = f.policies[BASELINE_NAME]
        ? f.policies[BASELINE_NAME].mean_obj
        : f.policies.P3_stoch_mpc.mean_obj;
      const diff = baseObj - f.policies.P3_stoch_mpc.mean_obj;
      const diffBadge = diff >= 0 ? "badge-good" : "badge-warn";
      const diffText =
        diff >= 0
          ? `P3 lower by ${diff.toFixed(0)} BDT`
          : `P1b lower by ${(-diff).toFixed(0)} BDT`;
      return `<div class="fam-card">
        <div class="fam-title">
          <span>${f.label}</span>
          <span class="badge ${diffBadge}">${diffText}</span>
        </div>
        <div class="fam-desc">${f.desc} (Avg outages: <strong>${f.mean_outage_hours}h</strong> / 72h · bar baseline: ${baseline.toFixed(0)} BDT)</div>
        ${bars}
      </div>`;
    }).join("");
  }

  function updateScrollHints() {
    document.querySelectorAll(".table-wrap").forEach((wrap) => {
      const hint = wrap.previousElementSibling;
      if (!hint || !hint.classList.contains("scroll-hint")) return;
      hint.classList.toggle("has-overflow", wrap.scrollWidth > wrap.clientWidth + 2);
    });
  }

  function bindEvents() {
    const themeBtn = document.getElementById("themeBtn");
    if (themeBtn) themeBtn.addEventListener("click", toggleTheme);

    const csvBtn = document.getElementById("downloadCsvBtn");
    if (csvBtn) csvBtn.addEventListener("click", downloadSummaryCsv);

    const failBtn = document.getElementById("openFailureBtn");
    if (failBtn) failBtn.addEventListener("click", openFailureComparison);

    const cmpBtn = document.getElementById("compareToggleBtn");
    if (cmpBtn) cmpBtn.addEventListener("click", toggleCompare);

    const resetBtn = document.getElementById("resetExplorerBtn");
    if (resetBtn) resetBtn.addEventListener("click", resetExplorer);

    const scSel = document.getElementById("scenarioSelect");
    if (scSel) {
      scSel.addEventListener("change", () => {
        focusedHourIdx = 0;
        renderTimeline();
      });
    }

    const legendBar = document.getElementById("legendBar");
    if (legendBar) {
      legendBar.addEventListener("click", (evt) => {
        const btn = evt.target.closest("[data-series]");
        if (btn) toggleSeries(btn.dataset.series);
      });
    }

    const polGrid = document.getElementById("policyCompareCards");
    if (polGrid) {
      polGrid.addEventListener("click", (evt) => {
        const card = evt.target.closest("[data-policy]");
        if (card) selectPolicy(card.dataset.policy);
      });
    }

    const catFilters = document.getElementById("catFilters");
    if (catFilters) {
      catFilters.addEventListener("click", (evt) => {
        const btn = evt.target.closest("[data-cat]");
        if (btn) filterAssumptions(btn.dataset.cat, btn);
      });
    }

    document.querySelectorAll('[data-action="zoom"]').forEach((btn) => {
      btn.addEventListener("click", () => openLightbox(btn));
    });

    const lb = document.getElementById("lightbox");
    if (lb) {
      lb.addEventListener("click", (evt) => {
        if (evt.target === lb) closeLightbox();
      });
    }
    const lbClose = document.getElementById("lightboxCloseBtn");
    if (lbClose) lbClose.addEventListener("click", closeLightbox);

    const topBtn = document.getElementById("backToTopBtn");
    if (topBtn) {
      topBtn.addEventListener("click", () => window.scrollTo({ top: 0, behavior: "smooth" }));
      window.addEventListener(
        "scroll",
        () => topBtn.classList.toggle("show", window.scrollY > 500),
        { passive: true }
      );
    }

    document.addEventListener("keydown", (evt) => {
      const lbOpen = lb && lb.classList.contains("open");
      if (evt.key === "Escape" && lbOpen) {
        closeLightbox();
      } else if (evt.key === "Tab" && lbOpen && lbClose) {
        evt.preventDefault();
        lbClose.focus();
      }
    });

    if (typeof ResizeObserver === "function") {
      const ro = new ResizeObserver(() => updateScrollHints());
      document.querySelectorAll(".table-wrap").forEach((wrap) => ro.observe(wrap));
    }
    window.addEventListener("resize", updateScrollHints, { passive: true });
    document.querySelectorAll("details").forEach((d) => {
      d.addEventListener("toggle", () => setTimeout(updateScrollHints, 0));
    });
  }

  // Keep anchor offsets exact even when the floating topbar wraps to two rows on phones.
  function syncTopbarHeight() {
    const bar = document.querySelector(".topbar");
    if (!bar) return;
    const apply = () => {
      const h = Math.ceil(bar.getBoundingClientRect().height);
      if (h > 0) document.documentElement.style.setProperty("--topbar-h", h + "px");
    };
    apply();
    if (typeof ResizeObserver === "function") {
      new ResizeObserver(apply).observe(bar);
    }
    window.addEventListener("resize", apply, { passive: true });
  }

  function initNavSpy() {
    const links = Array.from(document.querySelectorAll(".nav-links a[href^='#']"));
    if (!links.length || typeof IntersectionObserver !== "function") return;
    const linksById = new Map(links.map((a) => [a.getAttribute("href").slice(1), a]));
    const sections = Array.from(linksById.keys())
      .map((id) => document.getElementById(id))
      .filter(Boolean);
    if (!sections.length) return;
    const setActive = (id) => {
      links.forEach((a) => {
        const on = a.getAttribute("href") === "#" + id;
        a.classList.toggle("is-active", on);
        if (on) a.setAttribute("aria-current", "location");
        else a.removeAttribute("aria-current");
      });
    };
    const visible = new Set();
    const io = new IntersectionObserver(
      (entries) => {
        entries.forEach((e) => {
          if (e.isIntersecting) visible.add(e.target.id);
          else visible.delete(e.target.id);
        });
        const current = sections.find((s) => visible.has(s.id));
        if (current) setActive(current.id);
      },
      { rootMargin: "-32% 0px -58% 0px", threshold: 0 }
    );
    sections.forEach((s) => io.observe(s));
    window.addEventListener(
      "hashchange",
      () => {
        const id = window.location.hash.slice(1);
        if (id && linksById.has(id)) setActive(id);
      },
      { passive: true }
    );
  }

  function loadTimelines() {
    if (TIMELINES) {
      renderTimeline();
      return;
    }
    const readout = document.getElementById("chartLiveReadout");
    if (readout) readout.textContent = "Loading scenario timelines…";
    fetch(BOOT.timelinesUrl)
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json();
      })
      .then((data) => {
        TIMELINES = data;
        renderTimeline();
      })
      .catch((err) => {
        if (readout) readout.textContent = `Could not load scenario timelines (${err.message}).`;
      });
  }

  const initialTheme =
    document.documentElement.getAttribute("data-theme") === "dark" ? "dark" : "light";
  syncTopbarHeight();
  initNavSpy();
  bindEvents();
  applyTheme(initialTheme);
  renderFamilies();
  updateCompareBtn();
  updateScrollHints();
  loadTimelines();
})();
