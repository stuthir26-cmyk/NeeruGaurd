// QA smoke run for the demo journey screens (Member 4).
// Usage: start the frontend (npm run dev), then
//   node docs/qa/runs/ui_smoke.cjs [baseUrl] [screenshotDir]
// Visits all five pages at 1440 px and 390 px in English and Kannada, records
// horizontal scroll, slider/export/save controls, API calls and console errors,
// and saves a full-page screenshot of each.
const { chromium } = require("playwright");
const fs = require("fs");

const baseUrl = process.argv[2] || "http://localhost:5173";
const outDir = process.argv[3] || "qa-screens";
const pages = ["overview", "building", "plan", "maintenance", "impact"];

(async () => {
  fs.mkdirSync(outDir, { recursive: true });
  const browser = await chromium.launch();
  for (const [w, h] of [[1440, 900], [390, 844]]) {
    for (const loc of ["en", "kn"]) {
      const p = await browser.newPage({ viewport: { width: w, height: h } });
      const errors = [];
      const apiCalls = [];
      p.on("console", (m) => m.type() === "error" && errors.push(m.text()));
      p.on("request", (r) => r.url().includes("/api/") && apiCalls.push(r.url()));
      await p.goto(baseUrl);
      if (loc === "kn") await p.selectOption("select", "kn");
      const nav = w > 800 ? p.locator(".sidebar button") : p.locator(".mobile-navigation [role='radio'], .mobile-navigation button");
      for (const [i, page] of pages.entries()) {
        if ((await nav.count()) >= pages.length) await nav.nth(i).click();
        await p.waitForTimeout(300);
        const [scrollW, innerW] = await p.evaluate(() => [document.documentElement.scrollWidth, window.innerWidth]);
        console.log(JSON.stringify({
          width: w, locale: loc, page,
          horizontalScroll: scrollW > innerW,
          sliders: await p.locator("input[type=range]").count(),
          exportControls: await p.locator("button:has-text('Export'), a:has-text('Export')").count(),
          kengeriShown: (await p.evaluate(() => document.body.innerText)).includes("Kengeri"),
        }));
        await p.screenshot({ path: `${outDir}/${w}-${loc}-${page}.png`, fullPage: true });
      }
      console.log(`${w}px ${loc}: ${apiCalls.length} API calls, ${errors.length} console errors`);
      await p.close();
    }
  }
  await browser.close();
})();
