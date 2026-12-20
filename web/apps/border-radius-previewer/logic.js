(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'border-radius-previewer', name: 'Border Radius Previewer', tagline: 'Visual border radius editor',
    features: ['Set each corner on its own, in px or %, with optional elliptical corners (horizontal / vertical, like 40/20)', 'Live preview of the shape at the box size you choose',
      'The shortest border-radius shorthand plus the four longhand properties to copy', 'Shows the radii the browser really draws when corners are too big and overlap (the CSS scaling rule)',
      'Names the shape you made: rounded rectangle, pill, circle or ellipse']
  };

  const CORNERS = [['tl', 'Top left', 'top-left'], ['tr', 'Top right', 'top-right'], ['br', 'Bottom right', 'bottom-right'], ['bl', 'Bottom left', 'bottom-left']];

  /** "12", "12 6" or "12/6" → { h, v }. */
  function corner(text, label, unit) {
    const raw = String(text === undefined || text === null ? '' : text).trim();
    if (unit === 'px' && /%/.test(raw)) L.fail(`${label} has a % size: choose "Percent" as the unit (all corners use one unit).`);
    if (unit === '%' && /px/i.test(raw)) L.fail(`${label} has a px size: choose "Pixels" as the unit (all corners use one unit).`);
    const s = raw.replace(/px|%/gi, '').trim();
    if (s === '') return { h: 0, v: 0 };
    const parts = s.split(/\s*\/\s*|\s+/);
    if (parts.length > 2) L.fail(`${label}: give one size, or two as horizontal/vertical like 40/20.`);
    const max = unit === '%' ? 100 : 10000;
    const h = L.num(parts[0], label, { min: 0, max });
    const v = parts.length === 2 ? L.num(parts[1], label + ' (vertical)', { min: 0, max }) : h;
    return { h, v };
  }

  /** Shortest list for four corner values in CSS order (top-left, top-right, bottom-right, bottom-left). */
  function shortest(vals) {
    const [a, b, c, d] = vals;
    if (a === b && b === c && c === d) return [a];
    if (a === c && b === d) return [a, b];
    if (b === d) return [a, b, c];
    return vals;
  }
  function shorthand(cs, unit) {
    const f = x => (x === 0 ? '0' : L.fmtSmart(x, 3) + unit);
    const hs = cs.map(c => c.h), vs = cs.map(c => c.v);
    const h = shortest(hs).map(f).join(' ');
    if (hs.every((x, i) => x === vs[i])) return h;
    return `${h} / ${shortest(vs).map(f).join(' ')}`;
  }

  /** Radii in px as the browser draws them: scaled down together when adjacent corners would overlap (CSS Backgrounds 3, §5.5). */
  function effective(cs, unit, W, H) {
    const px = cs.map(c => ({ h: unit === '%' ? c.h / 100 * W : c.h, v: unit === '%' ? c.v / 100 * H : c.v }));
    const [tl, tr, br, bl] = px;
    const ratios = [[W, tl.h + tr.h], [W, bl.h + br.h], [H, tl.v + bl.v], [H, tr.v + br.v]].filter(([, s]) => s > 0).map(([side, s]) => side / s);
    const f = Math.min(1, ...ratios);
    return { f, radii: px.map(c => ({ h: c.h * f, v: c.v * f })) };
  }

  function shapeName(r, W, H) {
    const close = (a, b) => Math.abs(a - b) < 0.01;
    if (r.every(c => c.h === 0 && c.v === 0)) return 'Rectangle with square corners';
    if (r.every(c => close(c.h, W / 2) && close(c.v, H / 2))) return close(W, H) ? 'Circle' : 'Ellipse';
    const same = r.every(c => close(c.h, r[0].h) && close(c.v, r[0].v));
    if (same && close(r[0].h, r[0].v) && (close(r[0].h * 2, Math.min(W, H)))) return 'Pill (fully rounded ends)';
    return same ? 'Rounded rectangle' : 'Custom shape (corners differ)';
  }

  function showPreview(css) {
    if (typeof document === 'undefined' || !document.head) return;
    let s = document.getElementById('radius-preview-style');
    if (!s) { s = document.createElement('style'); s.id = 'radius-preview-style'; document.head.appendChild(s); }
    s.textContent = css;
  }

  const spec = {
    inputs: [
      { id: 'tl', label: 'Top left', type: 'text', value: '24', help: 'One size, or horizontal/vertical like 40/20.' },
      { id: 'tr', label: 'Top right', type: 'text', value: '24' },
      { id: 'br', label: 'Bottom right', type: 'text', value: '24' },
      { id: 'bl', label: 'Bottom left', type: 'text', value: '0' },
      { id: 'unit', label: 'Unit', type: 'select', value: 'px', options: [{ value: 'px', label: 'Pixels (px)' }, { value: '%', label: 'Percent of the box (%)' }] },
      { id: 'w', label: 'Box width (px)', type: 'number', value: '240' },
      { id: 'h', label: 'Box height (px)', type: 'number', value: '140' },
      { id: 'color', label: 'Preview colour', type: 'color', value: '#26a69a' }
    ],
    compute(v) {
      showPreview('');
      const unit = v.unit === undefined || v.unit === '' ? 'px' : v.unit;
      L.choice({ px: 1, '%': 1 }, unit, 'unit');
      const W = L.num(v.w, 'Box width', { min: 1, max: 4000 }), H = L.num(v.h, 'Box height', { min: 1, max: 4000 });
      const color = String(v.color || '').trim();
      if (!/^#[0-9a-f]{6}$/i.test(color)) L.fail('Choose a preview colour (a hex code like #26a69a).');
      const cs = CORNERS.map(([id, label]) => corner(v[id], label, unit));
      const sh = shorthand(cs, unit);
      const eff = effective(cs, unit, W, H);
      const f = x => (x === 0 ? '0' : L.fmtSmart(x, 3) + unit);
      const longhand = CORNERS.map(([, , prop], i) => `border-${prop}-radius: ${cs[i].h === cs[i].v ? f(cs[i].h) : `${f(cs[i].h)} ${f(cs[i].v)}`};`).join('\n');
      const pxText = c => (L.round(c.h, 2) === L.round(c.v, 2) ? `${L.fmtSmart(L.round(c.h, 2), 2)}px` : `${L.fmtSmart(L.round(c.h, 2), 2)}px / ${L.fmtSmart(L.round(c.v, 2), 2)}px`);
      // Preview: the box scaled to fit, with the drawn radii scaled the same way.
      const s = Math.min(1, 320 / W, 220 / H);
      const r = eff.radii.map(c => `${L.round(c.h * s, 2)}px ${L.round(c.v * s, 2)}px`);
      showPreview(`.sa-results::before{content:"";display:block;width:${L.round(W * s, 2)}px;height:${L.round(H * s, 2)}px;background:${color};margin:0 0 16px;` +
        `border-top-left-radius:${r[0]};border-top-right-radius:${r[1]};border-bottom-right-radius:${r[2]};border-bottom-left-radius:${r[3]};}`);
      return {
        items: [
          { label: 'CSS', value: `border-radius: ${sh};` },
          { label: 'Shape', value: shapeName(eff.radii, W, H) },
          { label: 'Drawn radii (top-left, top-right, bottom-right, bottom-left)', value: eff.radii.map(pxText).join(' · ') },
          { label: 'Overlap scaling', value: eff.f < 1 ? `corners were too big for a ${L.fmtSmart(W, 2)} × ${L.fmtSmart(H, 2)} box, so the browser shrinks all of them to ${L.fmt(eff.f * 100, 1)}%` : 'none needed: the corners fit' }
        ],
        text: `border-radius: ${sh};\n\n/* the same, corner by corner */\n${longhand}`,
        note: (unit === '%' ? 'Percent sizes are measured from the box: horizontal from its width, vertical from its height, so the same % gives elliptical corners on a box that is not square. ' : '') +
          'Preview' + (s < 1 ? ` scaled to ${L.fmt(s * 100, 0)}% to fit` : ' at full size') + '. Content inside a rounded box is not clipped unless you add overflow: hidden.'
      };
    }
  };
  return { meta, spec, corner, shortest, shorthand, effective, shapeName };
});
