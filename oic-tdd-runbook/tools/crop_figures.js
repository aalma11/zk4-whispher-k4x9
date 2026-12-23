// Usage: node crop_figures.js <diagram.html> <out_dir> <crops.json> [scale=2]
// crops.json = [ { "name": "fig_switch", "sel": ["#sw1"], "pad": [30,40,30,0], "xmin": 0, "xmax": "#scope1:right",
//                  "hide": "all" | "none" | [elbowIndexes] } ]
//  sel   : CSS selectors; the crop is the union of their boxes (use "#card" for the whole diagram)
//  pad   : [top, right, bottom, left] in CSS px added around the union
//  xmin / xmax (optional): number, or "<selector>:left|right[+-px]" (e.g. ".scope:right+30") to cut the crop at another element
//  hide  : which elbow connectors (window.ELBOWS, by index) and their labels to hide in this crop. Default "all".
//          Use [] to keep every connector. Hide connectors whose other end is outside the crop.
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
(async () => {
  const [html, outDir, cropsFile, scale] = [process.argv[2], process.argv[3], process.argv[4], parseFloat(process.argv[5] || '2')];
  const crops = JSON.parse(fs.readFileSync(cropsFile, 'utf8'));
  fs.mkdirSync(outDir, { recursive: true });
  const b = await chromium.launch({ args: ['--no-sandbox'] });
  const p = await b.newPage({ viewport: { width: 1400, height: 1000 }, deviceScaleFactor: scale });
  await p.goto('file://' + path.resolve(html));
  await p.waitForTimeout(700);
  const card = await (await p.$('#card')).boundingBox();
  for (const c of crops) {
    const hide = c.hide === undefined ? 'all' : c.hide;
    await p.evaluate((hide) => {
      const paths = [...document.querySelectorAll('svg.conn path')].filter(x => x.getAttribute('marker-end'));   // elbow lines only (not the marker definition)
      paths.forEach((x, i) => x.style.display = (hide === 'all' || (Array.isArray(hide) && hide.includes(i))) ? 'none' : '');
      document.querySelectorAll('.elbowlabel').forEach(l => l.style.display = (hide === 'all') ? 'none' : '');
    }, hide);
    const box = await p.evaluate(({ sel, pad, xmin, xmax }) => {
      const cr = document.getElementById('card').getBoundingClientRect();
      let l = 1e9, t = 1e9, r = -1e9, bt = -1e9;
      sel.forEach(s => { const q = document.querySelector(s).getBoundingClientRect(); l = Math.min(l, q.left); t = Math.min(t, q.top); r = Math.max(r, q.right); bt = Math.max(bt, q.bottom); });
      const edge = v => { if (typeof v === 'number') return v; const m = v.match(/^(.*):(left|right)([+-]\d+)?$/); const q = document.querySelector(m[1]).getBoundingClientRect(); return (m[2] === 'left' ? q.left : q.right) - cr.left + (m[3] ? parseInt(m[3]) : 0); };
      let x0 = l - cr.left - pad[3], x1 = r - cr.left + pad[1];
      if (xmin !== undefined) x0 = edge(xmin);
      if (xmax !== undefined) x1 = edge(xmax);
      return { x0: Math.max(0, x0), y0: Math.max(0, t - cr.top - pad[0]), x1: Math.min(cr.width, x1), y1: Math.min(cr.height, bt - cr.top + pad[2]) };
    }, { sel: c.sel, pad: c.pad || [30, 30, 30, 30], xmin: c.xmin, xmax: c.xmax });
    await p.screenshot({ fullPage: true, path: path.join(outDir, c.name + '.png'),
      clip: { x: card.x + box.x0, y: card.y + box.y0, width: box.x1 - box.x0, height: box.y1 - box.y0 } });
    console.log(c.name, Math.round(box.x1 - box.x0), 'x', Math.round(box.y1 - box.y0));
  }
  await b.close();
})();
