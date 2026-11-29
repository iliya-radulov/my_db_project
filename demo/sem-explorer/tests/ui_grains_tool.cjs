// Drives the grain-by-grain page in a headless browser: node tests/ui_grains_tool.cjs URL [screenshot.png]   (SHOT_HEIGHT=1250 for a taller screenshot)
const { chromium } = require('playwright');
(async () => {
  const url = process.argv[2], shot = process.argv[3];
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1600, height: +process.env.SHOT_HEIGHT || 1000 }, deviceScaleFactor: 1 });
  const errors = []; page.on('pageerror', (e) => errors.push(String(e))); page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
  page.on('dialog', (d) => d.accept());
  const out = {};
  await page.goto(url); await page.waitForFunction(() => document.getElementById('file').textContent.length > 0);
  out.pix = await page.inputValue('#pix'); out.title = await page.title();
  await page.fill('#operator', 'tester'); await page.dispatchEvent('#operator', 'change');
  await page.fill('#npts', '40'); await page.click('#gen');
  await page.waitForFunction(() => S.points.length === 40);
  const z = page.locator('#zoom');
  const box = await z.boundingBox();
  const mark = async (dx, dy) => z.click({ position: { x: box.width / 2 + dx, y: box.height / 2 + dy } });
  // 14 points measured: tip, tip, side, side, Enter (the platelet is whatever lies under the cross: the test only checks the mechanics)
  for (let i = 0; i < 14; i++) {
    await mark(-70 - (i % 3) * 5, 0); await mark(70 + (i % 4) * 4, 0); await mark(0, -26); await mark(0, 26 + (i % 2) * 3);
    await page.keyboard.press('Enter'); await page.waitForTimeout(80);
  }
  // one point: only the two tips (thickness left out), one skipped with key 1, one with key 2, one undo
  await mark(-60, 0); await mark(60, 0); await page.keyboard.press('Enter'); await page.waitForTimeout(80);
  await page.keyboard.press('1'); await page.waitForTimeout(80);
  await page.keyboard.press('2'); await page.waitForTimeout(80);
  await mark(10, 10); await page.keyboard.press('Backspace');
  out.clicksAfterUndo = await page.evaluate(() => S.clicks.length);
  await page.waitForFunction(() => S.summary && S.summary.n_done >= 17, null, { timeout: 15000 });
  await page.waitForTimeout(900);                        // autosave
  out.summary = await page.evaluate(() => S.summary);
  out.status = (await page.textContent('#status')).trim();
  out.statsText = await page.textContent('#stats');
  out.byKeys = await page.evaluate(() => S.points.filter((p) => p.status === 'skipped').map((p) => p.skip_reason));
  if (shot) await page.screenshot({ path: shot });
  const page2 = await browser.newPage({ viewport: { width: 1600, height: 900 } });
  await page2.goto(url); await page2.waitForFunction(() => document.getElementById('file').textContent.length > 0);
  out.resumeShown = await page2.isVisible('#resume');
  await page2.click('#resumebtn'); await page2.waitForTimeout(400);
  out.resumedPoints = await page2.evaluate(() => S.points.length); out.resumedMeasured = await page2.evaluate(() => S.points.filter((p) => p.status === 'measured').length);
  out.errors = errors;
  console.log(JSON.stringify(out));
  await browser.close();
})().catch((e) => { console.error('FAIL', e); process.exit(1); });
