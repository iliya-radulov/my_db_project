// Drives the thickness tool in a headless browser: node tests/ui_thickness_tool.cjs URL [screenshot.png]   (SHOT_HEIGHT=1130 for a taller screenshot)
const { chromium } = require('playwright');
(async () => {
  const url = process.argv[2], shot = process.argv[3];
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1500, height: +process.env.SHOT_HEIGHT || 900 }, deviceScaleFactor: 1 });
  const errors = []; page.on('pageerror', (e) => errors.push(String(e))); page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
  const out = {};
  await page.goto(url); await page.waitForFunction(() => document.getElementById('file').textContent.length > 0);
  out.file = await page.textContent('#file'); out.pix = await page.inputValue('#pix'); out.pixsrc = await page.textContent('#pixsrc');
  await page.fill('#operator', 'tester'); await page.dispatchEvent('#operator', 'change');
  await page.click('#gen'); await page.waitForFunction(() => S.lines.length === 16);
  out.lines = await page.evaluate(() => S.lines.length);
  await page.waitForFunction(() => S.lines[0].candidates_nm && S.lines[0].candidates_nm.length >= 0);
  for (let i = 0; i < 12; i++) { await page.keyboard.press('a'); await page.keyboard.press('Enter'); await page.waitForTimeout(150); }
  await page.waitForFunction(() => S.summary && S.summary.n_lines >= 10, null, { timeout: 15000 });
  out.summary = await page.evaluate(() => S.summary);
  out.status = (await page.textContent('#status')).trim();
  // remove one confirmed edge by clicking on it in the profile, add one elsewhere
  await page.evaluate(() => select(0));
  await page.waitForTimeout(300);
  const before = await page.evaluate(() => S.lines[0].confirmed_nm.length);
  const click = await page.evaluate(() => { const G = profGeom(); const s = S.lines[0].confirmed_nm[0]; const r = G.c.getBoundingClientRect(); return { x: r.left + (PROF.padL + (s / G.sMax) * G.W) * (r.width / G.c.width), y: r.top + 100 }; });
  await page.mouse.click(click.x, click.y); await page.waitForTimeout(200);
  out.removed = before - (await page.evaluate(() => S.lines[0].confirmed_nm.length));
  await page.waitForTimeout(1200);                       // autosave
  if (shot) await page.screenshot({ path: shot });
  // a second session offers to resume the record
  const page2 = await browser.newPage({ viewport: { width: 1500, height: 900 } });
  await page2.goto(url); await page2.waitForFunction(() => document.getElementById('file').textContent.length > 0);
  out.resumeShown = await page2.isVisible('#resume');
  out.errors = errors;
  console.log(JSON.stringify(out));
  await browser.close();
})().catch((e) => { console.error('FAIL', e); process.exit(1); });
