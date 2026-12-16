(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'box-shadow-generator', name: 'Box Shadow Generator', tagline: 'Design CSS box shadows visually',
    features: ['Several shadow layers, outer or inset', 'Colour with a separate opacity, as design tools show it', 'How far the shadow reaches outside the box on each side', 'Optional Tailwind CSS class', 'Presets you can start from'] };
  const NAMED = { black: '000000', white: 'ffffff', red: 'ff0000', lime: '00ff00', green: '008000', blue: '0000ff', yellow: 'ffff00', cyan: '00ffff', aqua: '00ffff', magenta: 'ff00ff', fuchsia: 'ff00ff',
    gray: '808080', grey: '808080', silver: 'c0c0c0', maroon: '800000', olive: '808000', purple: '800080', teal: '008080', navy: '000080', orange: 'ffa500', pink: 'ffc0cb',
    brown: 'a52a2a', gold: 'ffd700', indigo: '4b0082', violet: 'ee82ee', coral: 'ff7f50', salmon: 'fa8072', crimson: 'dc143c', tomato: 'ff6347', turquoise: '40e0d0', skyblue: '87ceeb', khaki: 'f0e68c', beige: 'f5f5dc', ivory: 'fffff0', lavender: 'e6e6fa', tan: 'd2b48c', chocolate: 'd2691e' };
  /** CSS colour text → {r, g, b, a} (0-255, alpha 0-1). Hex, rgb()/rgba(), hsl()/hsla(), common names, transparent. */
  function parseColor(input, label) {
    const s = String(input || '').trim().toLowerCase();
    const bad = () => L.fail(`${label}: "${String(input || '').trim()}" is not a colour. Use #RRGGBB, rgb(…), hsl(…) or a name like red.`);
    if (!s) L.fail(`${label}: enter a colour.`);
    if (s === 'transparent') return { r: 0, g: 0, b: 0, a: 0 };
    let hex = NAMED[s];
    if (!hex && s[0] === '#') {
      const h = s.slice(1);
      if (!/^[0-9a-f]+$/.test(h) || ![3, 4, 6, 8].includes(h.length)) bad();
      hex = h.length <= 4 ? h.split('').map(c => c + c).join('') : h;
    }
    if (hex) return { r: parseInt(hex.slice(0, 2), 16), g: parseInt(hex.slice(2, 4), 16), b: parseInt(hex.slice(4, 6), 16), a: hex.length === 8 ? Math.round(parseInt(hex.slice(6, 8), 16) / 255 * 1000) / 1000 : 1 };
    const m = /^(rgba?|hsla?)\(\s*([^)]*)\)$/.exec(s);
    if (!m) bad();
    const parts = m[2].includes(',') ? m[2].split(',').map(x => x.trim()) : m[2].replace('/', ' / ').split(/\s+/).filter(x => x && x !== '/');
    if (parts.length !== 3 && parts.length !== 4) bad();
    const numPart = (x, max, pctScale) => {
      const isPct = x.endsWith('%');
      const n = Number(isPct ? x.slice(0, -1) : x);
      if (!/^[-+]?(\d+\.?\d*|\.\d+)%?$/.test(x) || !Number.isFinite(n)) bad();
      const val = isPct ? n / 100 * pctScale : n;
      if (val < 0 || val > max) L.fail(`${label}: "${x}" is out of range.`);
      return val;
    };
    const a = parts.length === 4 ? numPart(parts[3], 1, 1) : 1;
    if (m[1][0] === 'r') return { r: Math.round(numPart(parts[0], 255, 255)), g: Math.round(numPart(parts[1], 255, 255)), b: Math.round(numPart(parts[2], 255, 255)), a };
    const hRaw = Number(parts[0].replace(/deg$/, ''));
    if (!/^[-+]?(\d+\.?\d*|\.\d+)(deg)?$/.test(parts[0]) || !Number.isFinite(hRaw)) bad();
    if (!parts[1].endsWith('%') || !parts[2].endsWith('%')) L.fail(`${label}: in hsl() saturation and lightness need a % sign.`);
    const hh = ((hRaw % 360) + 360) % 360 / 360, sat = numPart(parts[1], 1, 1), lig = numPart(parts[2], 1, 1);
    const f = n => { const k = (n + hh * 12) % 12; return lig - sat * Math.min(lig, 1 - lig) * Math.max(-1, Math.min(k - 3, 9 - k, 1)); };
    return { r: Math.round(f(0) * 255), g: Math.round(f(8) * 255), b: Math.round(f(4) * 255), a };
  }
  function hex6(c) { return '#' + [c.r, c.g, c.b].map(x => Math.round(x).toString(16).padStart(2, '0')).join(''); }
  /** Shortest exact CSS for a colour: #rrggbb when opaque, else rgba(). */
  function cssColor(c) { return c.a >= 1 ? hex6(c) : `rgba(${Math.round(c.r)}, ${Math.round(c.g)}, ${Math.round(c.b)}, ${Number(c.a.toFixed(3))})`; }

  const PRESETS = {
    soft: [{ x: '0', y: '1', blur: '3', spread: '0', color: '#000000', opacity: '10', inset: 'no' }, { x: '0', y: '1', blur: '2', spread: '-1', color: '#000000', opacity: '10', inset: 'no' }],
    medium: [{ x: '0', y: '4', blur: '6', spread: '-1', color: '#000000', opacity: '10', inset: 'no' }, { x: '0', y: '2', blur: '4', spread: '-2', color: '#000000', opacity: '10', inset: 'no' }],
    large: [{ x: '0', y: '20', blur: '25', spread: '-5', color: '#000000', opacity: '10', inset: 'no' }, { x: '0', y: '8', blur: '10', spread: '-6', color: '#000000', opacity: '10', inset: 'no' }],
    inset: [{ x: '0', y: '2', blur: '4', spread: '0', color: '#000000', opacity: '5', inset: 'yes' }]
  };

  /** L.num, but refuses 0x/0b/0o forms and other non-decimal text. */
  function plainNum(s, label, o) {
    if (!/^[-+]?(\d+\.?\d*|\.\d+)$/.test(String(s).trim().replace(/,/g, ''))) L.fail(`Enter a valid number for ${label}.`);
    return L.num(s, label, o);
  }

  /** Validated layers from the grid rows (blank rows skipped). */
  function parseLayers(rows, unit) {
    const lim = unit === 'px' ? 1000 : 50;
    const out = [];
    (rows || []).forEach((r, i) => {
      const vals = ['x', 'y', 'blur', 'spread', 'color', 'opacity'].map(k => String(r[k] === undefined ? '' : r[k]).trim());
      if (vals.every(s => s === '')) return;
      // "4px" is accepted when px is the chosen unit; any other unit is refused rather than silently converted.
      const n = (k, label, o) => { const s = String(r[k] === undefined ? '' : r[k]).trim().replace(new RegExp('(\\d)' + unit + '$'), '$1'); return s === '' ? 0 : plainNum(s, `Layer ${i + 1} ${label}`, Object.assign({ min: -lim, max: lim }, o)); };
      const layer = { x: n('x', 'X offset'), y: n('y', 'Y offset'), blur: n('blur', 'blur', { min: 0 }), spread: n('spread', 'spread'), inset: r.inset === 'yes' };
      const c = parseColor(String(r.color || '').trim() || '#000000', `Layer ${i + 1} colour`);
      const opRaw = String(r.opacity === undefined ? '' : r.opacity).trim();
      const op = opRaw === '' ? 100 : plainNum(opRaw.replace(/%$/, ''), `Layer ${i + 1} opacity`, { min: 0, max: 100 });
      layer.color = { r: c.r, g: c.g, b: c.b, a: Math.round(c.a * op / 100 * 1000) / 1000 };
      out.push(layer);
    });
    if (!out.length) L.fail('Add at least one shadow layer.');
    if (out.length > 20) L.fail('Use at most 20 shadow layers.');
    return out;
  }

  function len(n, unit) { return n === 0 ? '0' : L.round(n, 3) + unit; }

  function layerCss(l, unit) {
    return (l.inset ? 'inset ' : '') + [l.x, l.y, l.blur, l.spread].map(n => len(n, unit)).join(' ') + ' ' + cssColor(l.color);
  }

  /** How far outer shadows reach past each edge of the box (inset shadows stay inside). */
  function reach(layers) {
    const r = { top: 0, right: 0, bottom: 0, left: 0 };
    for (const l of layers) {
      if (l.inset || l.color.a === 0) continue;
      const grow = l.spread + l.blur;
      r.top = Math.max(r.top, grow - l.y); r.bottom = Math.max(r.bottom, grow + l.y);
      r.left = Math.max(r.left, grow - l.x); r.right = Math.max(r.right, grow + l.x);
    }
    return r;
  }

  function tailwind(layers, unit) {
    return 'shadow-[' + layers.map(l => layerCss(l, unit).replace(/,\s*/g, ',').replace(/ /g, '_')).join(',') + ']';
  }

  const spec = {
    inputs: [
      { id: 'preset', label: 'Start from', type: 'select', value: 'custom', options: [{ value: 'custom', label: 'My layers below' }, { value: 'soft', label: 'Preset: soft' }, { value: 'medium', label: 'Preset: medium' }, { value: 'large', label: 'Preset: large' }, { value: 'inset', label: 'Preset: inset' }] },
      { id: 'layers', label: 'Shadow layers', type: 'rows', rowName: 'layer', columns: [
        { id: 'x', label: 'X', type: 'number', value: '0' }, { id: 'y', label: 'Y', type: 'number', value: '4' },
        { id: 'blur', label: 'Blur', type: 'number', value: '6' }, { id: 'spread', label: 'Spread', type: 'number', value: '0' },
        { id: 'color', label: 'Colour', placeholder: '#000000', value: '#000000' }, { id: 'opacity', label: 'Opacity %', type: 'number', value: '10' },
        { id: 'inset', label: 'Inset', type: 'select', options: ['no', 'yes'], value: 'no' }],
        value: [{ x: '0', y: '4', blur: '6', spread: '-1', color: '#000000', opacity: '10', inset: 'no' }, { x: '0', y: '2', blur: '4', spread: '-2', color: '#000000', opacity: '10', inset: 'no' }] },
      { id: 'unit', label: 'Unit', type: 'select', value: 'px', options: ['px', 'rem', 'em'] },
      { id: 'tailwind', label: 'Also give a Tailwind CSS class', type: 'checkbox', value: false }
    ],
    compute(v) {
      if (!['px', 'rem', 'em'].includes(v.unit)) L.fail('Choose a unit.');
      if (v.preset !== 'custom' && !PRESETS[v.preset]) L.fail('Choose a preset.');
      const layers = parseLayers(v.preset === 'custom' ? v.layers : PRESETS[v.preset], v.unit);
      const value = layers.map(l => layerCss(l, v.unit)).join(',\n            ');
      const css = 'box-shadow: ' + value + ';' + (v.tailwind ? '\n\n/* Tailwind */\n' + tailwind(layers, v.unit) : '');
      const r = reach(layers);
      return {
        swatch: hex6(layers[0].color),
        items: [{ label: 'Reaches outside the box', value: ['top', 'right', 'bottom', 'left'].map(k => k + ' ' + len(L.round(r[k], 3), v.unit)).join(', ') },
          { label: 'Layers', value: layers.length + (layers.some(l => l.inset) ? ' (' + layers.filter(l => l.inset).length + ' inset)' : '') },
          { label: 'First layer colour', value: cssColor(layers[0].color) }],
        text: css, filename: 'box-shadow.css',
        table: { columns: ['Layer', 'X', 'Y', 'Blur', 'Spread', 'Colour', 'Inset'], rows: layers.map((l, i) => [i + 1, len(l.x, v.unit), len(l.y, v.unit), len(l.blur, v.unit), len(l.spread, v.unit), cssColor(l.color), l.inset ? 'yes' : 'no']) },
        note: 'The first layer is drawn on top. "Reaches outside" tells you how much room (padding or margin) to leave so a parent with overflow: hidden does not clip the shadow. This page cannot draw the shadow itself: paste the CSS into your page or browser dev tools to see it.'
      };
    }
  };
  return { meta, spec, parseColor, parseLayers, layerCss, reach, tailwind, PRESETS };
});
