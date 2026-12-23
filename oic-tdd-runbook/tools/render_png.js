// Usage: node render_png.js <diagram.html> <out.png> [scale=2]
// Screenshots the #card element (the whole diagram) with a narrow viewport so the width stays fixed.
const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const b = await chromium.launch({ args: ['--no-sandbox'] });
  const p = await b.newPage({ viewport: { width: 1400, height: 1000 }, deviceScaleFactor: parseFloat(process.argv[4] || '2') });
  await p.goto('file://' + path.resolve(process.argv[2]));
  await p.waitForTimeout(700);
  const el = await p.$('#card');
  console.log('card size', JSON.stringify(await el.boundingBox()));
  await el.screenshot({ path: path.resolve(process.argv[3]) });
  await b.close();
})();
