import assert from "node:assert/strict";
import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { chromium } from "playwright";
import AxeBuilder from "@axe-core/playwright";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(__dirname, "..", "..");
const SITE_DIR = path.join(REPO_ROOT, "site");

const vercelCfg = JSON.parse(fs.readFileSync(path.join(REPO_ROOT, "vercel.json"), "utf8"));
const claims = JSON.parse(fs.readFileSync(path.join(SITE_DIR, "assets", "claims.json"), "utf8"));
const globalHeaders = Object.fromEntries(
  (vercelCfg.headers.find((h) => h.source === "/(.*)")?.headers || []).map((kv) => [kv.key, kv.value])
);

const MIME = {
  ".html": "text/html; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".woff2": "font/woff2",
  ".webp": "image/webp",
  ".png": "image/png",
  ".svg": "image/svg+xml",
  ".txt": "text/plain; charset=utf-8",
  ".xml": "application/xml; charset=utf-8",
};

function startServer() {
  return new Promise((resolve) => {
    const server = http.createServer((req, res) => {
      const urlPath = (req.url || "/").split("?")[0];
      const rel = urlPath === "/" ? "index.html" : urlPath.replace(/^\/+/, "");
      const filePath = path.resolve(SITE_DIR, rel);
      if (
        !filePath.startsWith(SITE_DIR) ||
        !fs.existsSync(filePath) ||
        fs.statSync(filePath).isDirectory()
      ) {
        res.writeHead(404);
        res.end("Not found");
        return;
      }
      const ext = path.extname(filePath).toLowerCase();
      res.writeHead(200, {
        "Content-Type": MIME[ext] || "application/octet-stream",
        ...globalHeaders,
      });
      fs.createReadStream(filePath).pipe(res);
    });
    server.listen(0, "127.0.0.1", () => {
      const addr = server.address();
      resolve({ server, baseUrl: `http://127.0.0.1:${addr.port}` });
    });
  });
}

async function settleFrames(page) {
  await page.evaluate(
    () =>
      new Promise((resolve) =>
        requestAnimationFrame(() => requestAnimationFrame(resolve))
      )
  );
}

// Scroll through every viewport slice so offscreen `content-visibility: auto` sections
// recompute styles under the new theme before axe scans the full DOM.
async function renderLazySections(page) {
  await page.evaluate(async () => {
    const step = Math.max(300, Math.floor(window.innerHeight * 0.8));
    for (let y = 0; y <= document.documentElement.scrollHeight; y += step) {
      window.scrollTo(0, y);
      await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
    }
    window.scrollTo(0, 0);
  });
  await settleFrames(page);
}

async function main() {
  const { server, baseUrl } = await startServer();
  const browser = await chromium.launch();
  try {
    const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
    const page = await context.newPage();
    // Collapse CSS transitions so theme-toggle axe scans never read mid-transition colours.
    await page.emulateMedia({ reducedMotion: "reduce" });

    const consoleErrors = [];
    const pageErrors = [];
    const failedReqs = [];

    page.on("console", (msg) => {
      if (msg.type() === "error") consoleErrors.push(msg.text());
    });
    page.on("pageerror", (err) => pageErrors.push(String(err)));
    page.on("response", (res) => {
      if (res.status() >= 400) failedReqs.push(`${res.status()} ${res.url()}`);
    });

    // 1. Desktop 1440x900 Light Mode + strict CSP/HSTS headers + axe
    const mainRes = await page.goto(baseUrl + "/", { waitUntil: "networkidle" });
    const respHeaders = mainRes.headers();
    assert.ok(
      respHeaders["content-security-policy"]?.includes("style-src 'self'") &&
        !respHeaders["content-security-policy"]?.includes("unsafe-inline"),
      `CSP must omit unsafe-inline: ${respHeaders["content-security-policy"]}`
    );
    assert.ok(
      respHeaders["strict-transport-security"]?.includes("max-age="),
      `Missing Strict-Transport-Security header: ${respHeaders["strict-transport-security"]}`
    );
    await settleFrames(page);
    assert.equal(await page.getAttribute("html", "data-theme"), "light", "Default theme must be light");
    const deskOverflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    assert.ok(deskOverflow <= 1, `Desktop horizontal overflow: ${deskOverflow}px`);
    const svgLen = await page.locator("#timelineSvg").evaluate((el) => el.innerHTML.length);
    assert.ok(svgLen > 1000, "#timelineSvg did not render timeline paths");

    const lightAxe = await new AxeBuilder({ page }).analyze();
    assert.equal(
      lightAxe.violations.length,
      0,
      `Light mode axe violations: ${JSON.stringify(lightAxe.violations.map((v) => ({ id: v.id, nodes: v.nodes.length })))}`
    );

    // 2. Compare mode (keyboard Enter toggle + click preset) + keyboard SVG readout + lightbox focus/Escape
    const cmpBtn = page.locator("#compareToggleBtn");
    await cmpBtn.focus();
    await page.keyboard.press("Enter");
    assert.equal(await cmpBtn.getAttribute("aria-pressed"), "true", "Enter must toggle compare mode on");
    await page.keyboard.press("Enter");
    assert.equal(await cmpBtn.getAttribute("aria-pressed"), "false", "Enter must toggle compare mode off");

    const singleSvg = page.locator("#timelineSvg");
    await singleSvg.focus();
    const readoutBefore = await page.locator("#chartLiveReadout").innerText();
    await page.keyboard.press("ArrowRight");
    const readoutAfter = await page.locator("#chartLiveReadout").innerText();
    assert.ok(readoutAfter.length > 0 && readoutAfter !== readoutBefore, "ArrowRight on timeline SVG must update readout");

    await page.click("#openFailureBtn");
    await page.locator("#compareChartWrap").waitFor({ state: "visible" });
    const bannerText = await page.locator("#compareWinnerBanner").innerText();
    assert.ok(
      bannerText.includes(claims.fail_banner_delta),
      `Expected winner banner to include ${claims.fail_banner_delta}, got: ${bannerText}`
    );
    assert.ok((await page.locator("#compareSvgLeft").evaluate((el) => el.innerHTML.length)) > 1000);
    assert.ok((await page.locator("#compareSvgRight").evaluate((el) => el.innerHTML.length)) > 1000);

    const firstZoom = page.locator(".fig-zoom").first();
    await firstZoom.click();
    assert.equal(await page.getAttribute("#lightbox", "aria-hidden"), "false");
    assert.equal(await page.evaluate(() => document.activeElement?.id), "lightboxCloseBtn");
    await page.keyboard.press("Escape");
    assert.equal(await page.getAttribute("#lightbox", "aria-hidden"), "true");
    const restoredToZoom = await firstZoom.evaluate((el) => el === document.activeElement);
    assert.ok(restoredToZoom, "Closing lightbox with Escape must restore focus to triggering button");

    // 3. Dark Mode + axe + reload persistence
    await page.click("#themeBtn");
    await renderLazySections(page);
    assert.equal(await page.getAttribute("html", "data-theme"), "dark");
    assert.equal(await page.getAttribute("#themeBtn", "aria-pressed"), "true");
    const darkAxe = await new AxeBuilder({ page }).analyze();
    assert.equal(
      darkAxe.violations.length,
      0,
      `Dark mode axe violations: ${JSON.stringify(darkAxe.violations.map((v) => ({ id: v.id, nodes: v.nodes.length })))}`
    );
    await page.reload({ waitUntil: "networkidle" });
    await settleFrames(page);
    assert.equal(await page.getAttribute("html", "data-theme"), "dark", "Dark theme must persist across reload");
    await page.click("#themeBtn");
    await settleFrames(page);
    assert.equal(await page.getAttribute("html", "data-theme"), "light");

    // 4. Mobile 390x844 overflow + chart touch-action + mobile axe
    await page.setViewportSize({ width: 390, height: 844 });
    await renderLazySections(page);
    const mobOverflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    assert.ok(mobOverflow <= 1, `Mobile horizontal overflow: ${mobOverflow}px`);
    const touchAction = await page.locator("#singleChartWrap").evaluate((el) => getComputedStyle(el).touchAction);
    assert.ok(touchAction.includes("pan-x"), `Expected pan-x in touch-action, got: ${touchAction}`);
    const mobileAxe = await new AxeBuilder({ page }).analyze();
    assert.equal(
      mobileAxe.violations.length,
      0,
      `Mobile axe violations: ${JSON.stringify(mobileAxe.violations.map((v) => ({ id: v.id, nodes: v.nodes.length })))}`
    );

    // 4b. Ultra-narrow 320x568 viewport overflow check
    await page.setViewportSize({ width: 320, height: 568 });
    await settleFrames(page);
    const tinyOverflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    assert.ok(tinyOverflow <= 1, `320px horizontal overflow: ${tinyOverflow}px`);

    assert.deepEqual(consoleErrors, [], `Console errors: ${consoleErrors.join(" | ")}`);
    assert.deepEqual(pageErrors, [], `Page errors: ${pageErrors.join(" | ")}`);
    assert.deepEqual(failedReqs, [], `Failed HTTP requests: ${failedReqs.join(" | ")}`);

    // 4c. Research Details page (/research.html): light/dark axe=0, 1440/390 overflow=0, familyGrid & filter
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto(baseUrl + "/research.html", { waitUntil: "networkidle" });
    await renderLazySections(page);
    const rDeskOverflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    assert.ok(rDeskOverflow <= 1, `Research desktop overflow: ${rDeskOverflow}px`);
    const famCount = await page.locator("#familyGrid .fam-card").count();
    assert.equal(famCount, 9, `Expected 9 family cards on research.html, got ${famCount}`);
    const rLightAxe = await new AxeBuilder({ page }).analyze();
    assert.equal(
      rLightAxe.violations.length,
      0,
      `Research light axe violations: ${JSON.stringify(rLightAxe.violations.map((v) => ({ id: v.id, nodes: v.nodes.length })))}`
    );
    await page.click("#themeBtn");
    await renderLazySections(page);
    const rDarkAxe = await new AxeBuilder({ page }).analyze();
    assert.equal(
      rDarkAxe.violations.length,
      0,
      `Research dark axe violations: ${JSON.stringify(rDarkAxe.violations.map((v) => ({ id: v.id, nodes: v.nodes.length })))}`
    );
    await page.click("#themeBtn");
    await page.setViewportSize({ width: 390, height: 844 });
    await settleFrames(page);
    const rMobOverflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    assert.ok(rMobOverflow <= 1, `Research mobile overflow: ${rMobOverflow}px`);
    assert.deepEqual(consoleErrors, [], `Console errors after research.html: ${consoleErrors.join(" | ")}`);
    assert.deepEqual(pageErrors, [], `Page errors after research.html: ${pageErrors.join(" | ")}`);
    assert.deepEqual(failedReqs, [], `Failed HTTP requests after research.html: ${failedReqs.join(" | ")}`);

    // 5. Offline single-file file:// load with zero external requests
    const offPage = await browser.newPage({ viewport: { width: 1280, height: 800 } });
    const offErrors = [];
    const extReqs = [];
    offPage.on("pageerror", (err) => offErrors.push(String(err)));
    offPage.on("console", (msg) => {
      if (msg.type() === "error") offErrors.push(msg.text());
    });
    offPage.on("request", (req) => {
      const url = req.url();
      if (!url.startsWith("file:") && !url.startsWith("data:") && !url.startsWith("blob:")) {
        extReqs.push(url);
      }
    });
    const offUrl = pathToFileURL(path.join(SITE_DIR, "gridforge_offline.html")).href;
    await offPage.goto(offUrl, { waitUntil: "load" });
    const offSvgLen = await offPage.locator("#timelineSvg").evaluate((el) => el.innerHTML.length);
    assert.ok(offSvgLen > 1000, "Offline backup #timelineSvg failed to render");
    assert.deepEqual(offErrors, [], `Offline file errors: ${offErrors.join(" | ")}`);
    assert.deepEqual(extReqs, [], `Offline file made external requests: ${extReqs.join(" | ")}`);
    await offPage.close();

    console.log(
      "BROWSER AUDIT PASSED: light/dark/mobile axe=0, 1440/390/320 overflow=0, keyboard, compare, lightbox, theme persist, file:// offline (0 external reqs)."
    );
  } finally {
    await browser.close();
    server.close();
  }
}

main().catch((err) => {
  console.error("BROWSER AUDIT FAILED:", err);
  process.exit(1);
});
