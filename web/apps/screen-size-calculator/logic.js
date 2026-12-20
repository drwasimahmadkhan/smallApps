(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'screen-size-calculator', name: 'Screen Size Calculator', tagline: 'Width and height from diagonal',
    features: ['Width, height and area of a TV, monitor, laptop or phone screen from its diagonal and shape', 'Inches and centimetres both ways',
      'Any aspect ratio: 16:9, 21:9, 4:3, 19.5:9 or 2.35:1', 'Compare two screens by real viewing area (a 4:3 screen is bigger than a 16:9 one of the same inches)'] };

  const CM = 2.54;
  const UNITS = { in: { label: 'Inches', toIn: 1 }, cm: { label: 'Centimetres', toIn: 1 / CM } };

  /** "16:9", "16/9", "16 x 9", "2.35:1" or "2.35" -> width / height. */
  function parseRatio(text, label) {
    const s = String(text === undefined || text === null ? '' : text).trim();
    if (!s) L.fail(`Enter ${label}, like 16:9.`);
    const parts = s.split(/\s*(?::|\/|x|×)\s*/i);
    if (parts.length > 2) L.fail(`Write ${label} as two numbers, like 16:9 or 2.35:1.`);
    const a = L.num(parts[0], label, { positive: true, max: 1000 });
    const b = parts.length === 2 ? L.num(parts[1], label, { positive: true, max: 1000 }) : 1;
    const r = a / b;
    if (r > 10 || r < 0.1) L.fail(`${L.sentence(label)} must be between 1:10 and 10:1.`);
    return { r, text: parts.length === 2 ? `${parts[0]}:${parts[1]}` : `${parts[0]}:1` };
  }

  /** Width and height (same unit as the diagonal) for diagonal d and ratio r = w/h. */
  function sides(d, r) {
    const h = d / Math.sqrt(r * r + 1);
    return { w: h * r, h };
  }

  const blank = x => x === undefined || x === null || String(x).trim() === '';
  const both = inches => `${L.fmt(inches, 2)} in = ${L.fmt(inches * CM, 1)} cm`;

  const spec = {
    inputs: [
      { id: 'diag', label: 'Diagonal', type: 'number', value: '55' },
      { id: 'unit', label: 'Diagonal is in', type: 'select', value: 'in', options: Object.keys(UNITS).map(k => ({ value: k, label: UNITS[k].label })) },
      { id: 'ratio', label: 'Aspect ratio (width:height)', type: 'text', value: '16:9', help: 'TVs and most monitors 16:9, older TVs 4:3, ultrawide 21:9, many phones 19.5:9 or 20:9.' },
      { id: 'diag2', label: 'Compare with diagonal (optional, same unit)', type: 'number', value: '43' },
      { id: 'ratio2', label: 'Its aspect ratio (blank = same)', type: 'text', value: '' }
    ],
    compute(v) {
      const unit = L.choice(UNITS, v.unit, 'unit');
      const max = v.unit === 'cm' ? 2540 : 1000;
      const dIn = L.num(v.diag, 'Diagonal', { positive: true, max }) * unit.toIn;
      const ra = parseRatio(v.ratio, 'the aspect ratio');
      const s = sides(dIn, ra.r);
      const area = s.w * s.h;
      const items = [
        { label: 'Width', value: both(s.w) },
        { label: 'Height', value: both(s.h) },
        { label: 'Diagonal', value: both(dIn) },
        { label: 'Screen area', value: `${L.fmt(area, 1)} sq in = ${L.fmt(area * CM * CM / 10000, 3)} m²` },
        { label: 'Shape', value: `${ra.text} (width is ${L.fmtSmart(ra.r, 3)} × height)` }
      ];
      const rows = [['This screen', ra.text, L.fmt(dIn, 1), L.fmt(s.w, 1), L.fmt(s.h, 1), L.fmt(area, 0)]];
      if (!blank(v.diag2)) {
        const d2 = L.num(v.diag2, 'the diagonal to compare', { positive: true, max }) * unit.toIn;
        const rb = blank(v.ratio2) ? ra : parseRatio(v.ratio2, 'the second aspect ratio');
        const s2 = sides(d2, rb.r);
        const a2 = s2.w * s2.h;
        const diff = (area / a2 - 1) * 100;
        items.push({ label: 'Compared with the other screen', value: Math.abs(diff) < 0.005 ? 'same area' :
          `this one has ${L.fmt(Math.abs(diff), 1)}% ${diff > 0 ? 'more' : 'less'} area (${L.fmt(area, 0)} vs ${L.fmt(a2, 0)} sq in)`, highlight: true });
        rows.push(['Other screen', rb.text, L.fmt(d2, 1), L.fmt(s2.w, 1), L.fmt(s2.h, 1), L.fmt(a2, 0)]);
      }
      return {
        items,
        table: { caption: 'In inches', columns: ['Screen', 'Ratio', 'Diagonal', 'Width', 'Height', 'Area (sq in)'], rows },
        note: 'This is the visible picture area. The TV or laptop body is wider by its bezel (frame), so measure your wall or cabinet with a few cm to spare.'
      };
    }
  };
  return { meta, spec, sides, parseRatio };
});
