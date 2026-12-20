(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'ppi-calculator', name: 'PPI Calculator', tagline: 'Pixel density of a screen',
    features: ['Pixels per inch from resolution and diagonal (inches or cm)', 'Dot pitch, megapixels and the screen\'s physical width and height',
      'The distance beyond which single pixels can no longer be seen (20/20 vision)', 'Pixels per degree at your own viewing distance'] };

  const CM = 2.54;
  const ARCMIN = Math.tan(Math.PI / 180 / 60);   // one arc-minute: what 20/20 vision can just resolve
  const UNITS = { in: { label: 'Inches', toIn: 1 }, cm: { label: 'Centimetres', toIn: 1 / CM } };

  function ppi(w, h, dIn) { return Math.sqrt(w * w + h * h) / dIn; }
  /** Distance (inches) from which one pixel spans one arc-minute. */
  function blendDistance(p) { return 1 / (p * ARCMIN); }
  /** Pixels per degree of view at distance dIn (inches). */
  function ppd(p, dIn) { return 2 * dIn * p * Math.tan(Math.PI / 360); }

  function gcd(a, b) { while (b) { const t = a % b; a = b; b = t; } return a; }
  const blank = x => x === undefined || x === null || String(x).trim() === '';

  const spec = {
    inputs: [
      { id: 'w', label: 'Width in pixels', type: 'number', value: '1920' },
      { id: 'h', label: 'Height in pixels', type: 'number', value: '1080' },
      { id: 'diag', label: 'Diagonal screen size', type: 'number', value: '24' },
      { id: 'unit', label: 'Diagonal is in', type: 'select', value: 'in', options: Object.keys(UNITS).map(k => ({ value: k, label: UNITS[k].label })) },
      { id: 'dist', label: 'Your viewing distance in cm (optional)', type: 'number', value: '60', help: 'About 30 cm for a phone, 50 to 70 cm for a monitor, 2 to 3 m for a TV.' }
    ],
    compute(v) {
      const w = L.num(v.w, 'Width in pixels', { integer: true, min: 1, max: 100000 });
      const h = L.num(v.h, 'Height in pixels', { integer: true, min: 1, max: 100000 });
      const unit = L.choice(UNITS, v.unit, 'unit');
      const dIn = L.num(v.diag, 'Diagonal screen size', { positive: true, max: v.unit === 'cm' ? 2540 : 1000 }) * unit.toIn;
      if (dIn < 0.5) L.fail('A screen smaller than half an inch across is unlikely: check the diagonal and its unit.');
      const p = ppi(w, h, dIn);
      const wIn = w / p, hIn = h / p;
      const g = gcd(w, h);
      const blend = blendDistance(p);
      const items = [
        { label: 'Pixel density', value: `${L.fmt(p, 2)} PPI (${L.fmt(p / CM, 2)} pixels per cm)` },
        { label: 'Dot pitch (pixel size)', value: `${L.fmt(25.4 / p, 4)} mm` },
        { label: 'Total pixels', value: `${L.fmt(w * h, 0)} (${L.fmtSmart(w * h / 1e6, 2)} megapixels)` },
        { label: 'Screen width × height', value: `${L.fmt(wIn, 2)} × ${L.fmt(hIn, 2)} in (${L.fmt(wIn * CM, 1)} × ${L.fmt(hIn * CM, 1)} cm)` },
        { label: 'Aspect ratio', value: `${w / g}:${h / g}` },
        { label: 'Pixels blend together from', value: `${L.fmt(blend * CM, 0)} cm (${L.fmt(blend, 1)} in) away, for 20/20 vision` }
      ];
      if (!blank(v.dist)) {
        const dist = L.num(v.dist, 'Viewing distance', { positive: true, max: 10000 });
        const d = ppd(p, dist / CM);
        items.push({ label: `At ${L.fmtSmart(dist, 1)} cm`, value: `${L.fmt(d, 1)} pixels per degree: ` + (d >= 60 ? 'too fine to see single pixels (sharp, "retina")' : 'single pixels can be seen by sharp eyes'), highlight: true });
      }
      return {
        items,
        table: { caption: 'Same resolution at other sizes', columns: ['Diagonal (in)', 'PPI', 'Pixels blend from (cm)'],
          rows: [dIn / 2, dIn * 0.75, dIn, dIn * 1.5, dIn * 2].map(x => { const q = ppi(w, h, x); return [L.fmtSmart(x, 1), L.fmt(q, 1), L.fmt(blendDistance(q) * CM, 0)]; }) },
        note: 'Makers round the diagonal (a "6.1 inch" phone may be 6.06 in), so their PPI can differ slightly from this.'
      };
    }
  };
  return { meta, spec, ppi, blendDistance, ppd };
});
