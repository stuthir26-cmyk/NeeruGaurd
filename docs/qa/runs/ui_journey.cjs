// Member 4 demo journey (docs/qa/demo_journey.md) driven through the real UI with Playwright.
// Needs a freshly seeded backend on :8000 and `npm run dev` on :5173. Usage:
//   OUT_DIR=/tmp/qa node docs/qa/runs/ui_journey.cjs
const { chromium } = require('playwright');
(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 1000 }, acceptDownloads: true });
  const page = await ctx.newPage();
  const errors = [];
  const apiCalls = new Set();
  page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
  page.on('pageerror', e => errors.push(String(e)));
  page.on('request', r => { const u = new URL(r.url()); if (u.pathname.startsWith('/api/')) apiCalls.add(r.method() + ' ' + u.pathname.replace(/[0-9a-f-]{36}/g, ':id')); });
  const nav = async (name) => { await page.locator('.sidebar .nav-link', { hasText: name }).click(); await page.waitForTimeout(500); };
  const out = (s) => console.log(s);

  await page.goto(process.env.APP_URL || 'http://localhost:5173/');
  await page.waitForSelector('.hero');
  await page.waitForSelector('.ledger');
  out('overview ledger: ' + (await page.locator('.ledger').innerText()).replace(/\n/g, ' | '));
  await page.screenshot({ path: (process.env.OUT_DIR || '.') + '/1-overview.png', fullPage: true });

  // 1 building
  await nav('Building');
  out('building select: ' + await page.locator('.building-switcher select').inputValue());
  out('factor status: ' + await page.locator('#factor-status').innerText());
  const vals = await page.locator('.field-form input[type=number]').evaluateAll(els => els.map(e => e.value));
  out('fields: ' + vals.join(', '));
  await page.screenshot({ path: (process.env.OUT_DIR || '.') + '/2-building.png', fullPage: true });

  // 2-3 plan
  await nav('Water plan');
  await page.waitForSelector('.tank-studio');
  out('coverage: ' + (await page.locator('.source-panel__days').innerText()));
  out('provenance: ' + (await page.locator('.provenance').innerText()).replace(/\n/g, ' | '));
  await page.locator('#tank-size-typed').fill('1000');
  await page.waitForTimeout(300);
  const at1000 = await page.locator('.outcomes').innerText();
  await page.locator('#tank-size-typed').fill('2000');
  await page.waitForTimeout(800);
  const at2000 = await page.locator('.outcomes').innerText();
  out('1000: ' + at1000.replace(/\n/g, ' | '));
  out('2000: ' + at2000.replace(/\n/g, ' | '));
  out('capture: ' + await page.locator('.tank-studio__capture').innerText());
  // slider keyboard
  await page.locator('#tank-size').focus(); await page.keyboard.press('ArrowRight'); await page.waitForTimeout(200);
  out('after ArrowRight: ' + await page.locator('.tank-studio__value output').innerText());
  await page.locator('#tank-size-typed').fill('2000');
  await page.waitForTimeout(1000);
  // 4 quotes
  out('quotes table:\n' + await page.locator('.quote-table').innerText());
  out('why: ' + (await page.locator('.why-card').innerText()).replace(/\n/g, ' | '));
  await page.screenshot({ path: (process.env.OUT_DIR || '.') + '/3-plan.png', fullPage: true });
  // 5 save
  await page.locator('.save-plan button').click();
  await page.waitForSelector('.save-plan .success-message');
  out('saved: ' + await page.locator('.save-plan .success-message').innerText());
  await page.reload(); await page.waitForSelector('.hero');
  await nav('Water plan'); await page.waitForSelector('.saved-plan dl');
  out('saved plan after reload: ' + (await page.locator('.saved-plan dl').innerText()).replace(/\n/g, ' | '));

  // 6-7 maintenance
  await nav('Maintenance');
  await page.locator('#task-issue').fill('Clean the first-flush filter mesh');
  await page.locator('#task-assignee').fill('Caretaker');
  const btn = page.locator('.task-form-panel button[type=submit]');
  await Promise.all([btn.click(), btn.click({ force: true }).catch(() => {})]);
  await page.waitForSelector('.task-form-panel .success-message');
  await page.waitForTimeout(500);
  const count = await page.locator('.task-item h3', { hasText: 'Clean the first-flush filter mesh' }).count();
  out('tasks with that title (expect 1): ' + count);
  const item = page.locator('.task-item', { hasText: 'Clean the first-flush filter mesh' });
  out('new task: ' + (await item.innerText()).replace(/\n/g, ' | '));
  await item.locator('button', { hasText: 'Mark done' }).click();
  await item.locator('textarea').fill('Mesh cleaned');
  await item.locator('.completion-form button', { hasText: 'Mark done' }).click();
  await page.waitForTimeout(800);
  const doneItem = page.locator('.task-item', { hasText: 'Clean the first-flush filter mesh' });
  await doneItem.locator('button', { hasText: 'Show history' }).click();
  await page.waitForTimeout(500);
  out('done task: ' + (await doneItem.innerText()).replace(/\n/g, ' | '));
  await page.screenshot({ path: (process.env.OUT_DIR || '.') + '/4-maintenance.png', fullPage: true });

  // 8 records
  await nav('Impact');
  const addRec = async (cls, value, meter, date) => {
    await page.locator('.record-form .jelly-radio__option', { hasText: cls }).click();
    await page.locator('.record-form input[type=number]').fill(String(value));
    if (meter) await page.locator('.record-form input[maxlength="80"]').fill(meter);
    await page.locator('.record-form input[type=date]').fill(date);
    await page.locator('.record-form button[type=submit]').click();
    await page.waitForTimeout(600);
  };
  await addRec('Reported use', 400, null, '2026-12-01');
  await addRec('Dedicated meter', 20000, 'RM-09', '2026-11-24');
  await addRec('Dedicated meter', 20750, 'RM-09', '2026-12-01');
  out('evidence cards: ' + (await page.locator('.evidence-grid').innerText()).replace(/\n/g, ' | '));
  await page.screenshot({ path: (process.env.OUT_DIR || '.') + '/5-impact.png', fullPage: true });
  // 9 export
  for (const fmt of ['CSV', 'PDF']) {
    const [dl] = await Promise.all([page.waitForEvent('download'), page.locator('.export-panel button', { hasText: fmt }).click()]);
    const p = (process.env.OUT_DIR || '.') + '/export.' + fmt.toLowerCase();
    await dl.saveAs(p);
    out('downloaded ' + dl.suggestedFilename());
  }

  // Kannada + mobile
  await page.locator('.language-radio .jelly-radio__option', { hasText: 'ಕನ್ನಡ' }).click();
  await page.setViewportSize({ width: 390, height: 844 });
  await page.waitForTimeout(400);
  await page.screenshot({ path: (process.env.OUT_DIR || '.') + '/6-kn-impact-390.png', fullPage: true });
  await page.locator('.mobile-navigation .jelly-radio__option').nth(2).click();
  await page.waitForTimeout(800);
  await page.screenshot({ path: (process.env.OUT_DIR || '.') + '/7-kn-plan-390.png', fullPage: true });
  const hscroll = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
  out('horizontal scroll at 390 (plan, kn): ' + hscroll);
  for (const i of [0, 1, 3]) {
    await page.locator('.mobile-navigation .jelly-radio__option').nth(i).click(); await page.waitForTimeout(500);
    out(`hscroll page ${i}: ` + await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth));
  }
  await page.screenshot({ path: (process.env.OUT_DIR || '.') + '/8-kn-maint-390.png', fullPage: true });

  out('API calls: ' + [...apiCalls].sort().join(', '));
  out('console errors: ' + JSON.stringify(errors));
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
