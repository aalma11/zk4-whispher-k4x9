// Usage: node extract_shapes.js <diagram.html> <shapes.json>
// Reads the rendered diagram HTML and writes every box / container / arrow as a shape record.
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
(async () => {
  const b = await chromium.launch({ args: ['--no-sandbox'] });
  const p = await b.newPage({ viewport: { width: 1400, height: 1200 } });   // narrow viewport: the card shrinks to its content
  await p.goto('file://' + path.resolve(process.argv[2]));
  await p.waitForTimeout(600);
  const data = await p.evaluate(() => {
    const hex = c => {
      const m = c.match(/[\d.]+/g); if (!m) return null;
      const a = m.length > 3 ? parseFloat(m[3]) : 1; if (a === 0) return null;
      return '#' + [0, 1, 2].map(i => ('0' + Math.round(parseFloat(m[i])).toString(16)).slice(-2)).join('').toUpperCase();
    };
    const card = document.getElementById('card');
    const cr = card.getBoundingClientRect();
    const R = el => { const r = el.getBoundingClientRect(); return { x: r.left - cr.left, y: r.top - cr.top, w: r.width, h: r.height }; };
    const out = [];
    const rect = (el, o = {}) => {
      const cs = getComputedStyle(el);
      out.push(Object.assign({ kind: 'rect', ...R(el),
        fill: hex(cs.backgroundColor),
        stroke: parseFloat(cs.borderTopWidth) > 0 && cs.borderTopStyle !== 'none' ? hex(cs.borderTopColor) : null,
        strokeW: parseFloat(cs.borderTopWidth) || 0,
        dash: cs.borderTopStyle === 'dashed',
        radius: parseFloat(cs.borderTopLeftRadius) || 0,
        lines: [], align: 0, padL: parseFloat(cs.paddingLeft) || 0 }, o));
    };
    const textOf = el => Array.from(el.childNodes).filter(n => n.nodeType === 3).map(n => n.textContent.trim()).filter(Boolean).join(' ').replace('↻ ', '');
    const line = (el, text) => { const cs = getComputedStyle(el); return { t: text, size: parseFloat(cs.fontSize), bold: parseInt(cs.fontWeight) >= 600, color: hex(cs.color) }; };

    rect(card, { stroke: '#DADCE0', strokeW: 1, radius: 14 });
    card.querySelectorAll('*').forEach(el => {
      const c = el.classList;
      if (el.tagName === 'I' && el.parentElement.classList.contains('bar')) { rect(el, { stroke: null, radius: 0 }); return; }
      if (el.tagName === 'H1' || (el.tagName === 'P' && el.parentElement.classList.contains('hdr'))) {
        rect(el, { fill: null, stroke: null, strokeW: 0, lines: [line(el, el.textContent)], align: 0 }); return; }
      if (c.contains('lane') || c.contains('outer') || c.contains('scope') || c.contains('sw') || c.contains('gf') || c.contains('legend')) { rect(el); return; }
      if (c.contains('tag') || c.contains('otag')) { rect(el, { lines: [line(el, textOf(el))], align: 1 }); return; }
      if (c.contains('sh') || c.contains('swh')) { rect(el, { lines: [line(el, textOf(el))], align: 0 }); return; }
      if ((c.contains('main') || c.contains('fault')) && el.parentElement.classList.contains('sc')) { rect(el, { stroke: null, strokeW: 0, radius: 0 }); return; }
      if (c.contains('sec')) { rect(el, { fill: null, stroke: null, strokeW: 0, lines: [line(el, textOf(el))], align: 0, padL: 0 }); return; }
      if (c.contains('box')) {
        const lines = [line(el, textOf(el))];
        el.querySelectorAll(':scope > small').forEach(s => lines.push(line(s, s.textContent)));
        rect(el, { lines, align: 0 });
        const bd = el.querySelector(':scope > .badge');
        if (bd) rect(bd, { stroke: null, strokeW: 0, radius: 10, lines: [line(bd, bd.textContent)], align: 1, padL: 0 });
        return; }
      if (el.tagName === 'B' && el.parentElement.parentElement.classList.contains('legend')) { rect(el); return; }
      if (el.tagName === 'SPAN' && el.parentElement.classList.contains('legend')) {
        const r = R(el), bb = R(el.querySelector('b'));
        out.push({ kind: 'rect', x: bb.x + bb.w + 8, y: r.y, w: r.w - bb.w - 8, h: r.h, fill: null, stroke: null, strokeW: 0, dash: false, radius: 0,
          lines: [line(el, textOf(el))], align: 0, padL: 0 }); return; }
      if (c.contains('arr')) {
        const prev = el.previousElementSibling, next = el.nextElementSibling;
        const a = R(el), pv = R(prev), nx = R(next);
        out.push({ kind: 'arrow', pts: [[pv.x + pv.w + 3, a.y + a.h / 2], [nx.x - 3, a.y + a.h / 2]], color: '#5F6368', w: 2 });
        return; }
    });
    // elbow connectors declared by the page (window.ELBOWS) and their labels
    (window.ELBOWS || []).forEach(e => {
      const A = R(document.getElementById(e.from)), B = R(document.getElementById(e.to));
      const ex1 = A.x + A.w * e.fromFrac, ey1 = A.y + A.h, ex2 = B.x + B.w * e.toFrac, ey2 = B.y;
      const eym = (ey1 + ey2) / 2 + 6;
      out.push({ kind: 'arrow', pts: [[ex1, ey1], [ex1, eym], [ex2, eym], [ex2, ey2 - 2]], color: '#4285F4', w: 3 });
    });
    document.querySelectorAll('.elbowlabel').forEach(lbl => {
      rect(lbl, { fill: '#FFFFFF', stroke: '#4285F4', strokeW: 1, radius: 10, lines: [line(lbl, lbl.textContent)], align: 1, padL: 0 });
    });
    return { page: { w: cr.width, h: cr.height }, shapes: out };
  });
  fs.writeFileSync(path.resolve(process.argv[3]), JSON.stringify(data, null, 1));
  console.log('page', data.page, 'shapes', data.shapes.length);
  await b.close();
})();
