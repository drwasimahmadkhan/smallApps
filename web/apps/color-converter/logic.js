(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'color-converter', name: 'Color Converter', tagline: 'HEX, RGB and HSL conversion with preview',
    features: ['Accepts #hex, rgb(), hsl() or a colour picker', 'Outputs HEX, RGB, HSL, CMYK and CSS variables', 'Tints and shades table', 'Short hex and alpha supported'] };
  // A plain decimal such as 50, 12.5 or .5 (never "1.2.3", which would give NaN).
  const NUM = '(?:\\d+(?:\\.\\d+)?|\\.\\d+)';
  function parse(input) {
    const s = String(input || '').trim().toLowerCase();
    let m;
    if ((m = /^#?([0-9a-f]{3,4}|[0-9a-f]{6}|[0-9a-f]{8})$/.exec(s))) {
      let h = m[1]; if (h.length <= 4) h = h.split('').map(c => c + c).join('');
      return { r: parseInt(h.slice(0, 2), 16), g: parseInt(h.slice(2, 4), 16), b: parseInt(h.slice(4, 6), 16), a: h.length === 8 ? parseInt(h.slice(6), 16) / 255 : 1 };
    }
    if ((m = new RegExp(`^rgba?\\(\\s*(\\d+)\\s*[, ]\\s*(\\d+)\\s*[, ]\\s*(\\d+)\\s*(?:[,/]\\s*(${NUM}%?))?\\s*\\)$`).exec(s))) {
      const [r, g, b] = [m[1], m[2], m[3]].map(Number); if ([r, g, b].some(x => x > 255)) L.fail('RGB values must be 0 to 255.');
      return { r, g, b, a: alpha(m[4]) };
    }
    if ((m = new RegExp(`^hsla?\\(\\s*(-?${NUM})(?:deg)?\\s*[, ]\\s*(${NUM})%\\s*[, ]\\s*(${NUM})%\\s*(?:[,/]\\s*(${NUM}%?))?\\s*\\)$`).exec(s))) {
      const h = ((Number(m[1]) % 360) + 360) % 360, sat = Number(m[2]), l = Number(m[3]); if (sat > 100 || l > 100) L.fail('Saturation and lightness must be 0 to 100%.');
      return Object.assign(hslToRgb(h, sat, l), { a: alpha(m[4]) });
    }
    L.fail('Enter a colour like #3554d1, rgb(53, 84, 209) or hsl(228, 62%, 51%).');
  }
  function alpha(s) { if (s === undefined) return 1; const v = s.endsWith('%') ? Number(s.slice(0, -1)) / 100 : Number(s); if (!(v >= 0 && v <= 1)) L.fail('Alpha must be 0 to 1.'); return v; }
  function hslToRgb(h, s, l) {
    s /= 100; l /= 100; const k = n => (n + h / 30) % 12, a = s * Math.min(l, 1 - l);
    const f = n => Math.round(255 * (l - a * Math.max(-1, Math.min(k(n) - 3, 9 - k(n), 1))));
    return { r: f(0), g: f(8), b: f(4) };
  }
  function rgbToHsl({ r, g, b }) {
    r /= 255; g /= 255; b /= 255; const max = Math.max(r, g, b), min = Math.min(r, g, b), l = (max + min) / 2, d = max - min;
    let h = 0, s = 0;
    if (d) { s = d / (1 - Math.abs(2 * l - 1)); h = max === r ? ((g - b) / d) % 6 : max === g ? (b - r) / d + 2 : (r - g) / d + 4; h = (h * 60 + 360) % 360; }
    return { h: Math.round(h), s: Math.round(s * 100), l: Math.round(l * 100) };
  }
  const hex2 = n => n.toString(16).padStart(2, '0');
  /** Naive (uncalibrated) CMYK in % as used by most web tools. */
  function rgbToCmyk({ r, g, b }) {
    const k = 1 - Math.max(r, g, b) / 255;
    if (k >= 1) return { c: 0, m: 0, y: 0, k: 100 };
    const f = x => Math.round((1 - x / 255 - k) / (1 - k) * 100);
    return { c: f(r), m: f(g), y: f(b), k: Math.round(k * 100) };
  }
  /** Mix with white (tint) or black (shade) by p percent. */
  function mix(c, toward, p) {
    const f = x => Math.round(x + (toward - x) * p / 100);
    return { r: f(c.r), g: f(c.g), b: f(c.b), a: 1 };
  }
  function formats(c) {
    const hsl = rgbToHsl(c), a = Math.round(c.a * 100) / 100;
    return {
      hex: '#' + hex2(c.r) + hex2(c.g) + hex2(c.b) + (c.a < 1 ? hex2(Math.round(c.a * 255)) : ''),
      rgb: c.a < 1 ? `rgba(${c.r}, ${c.g}, ${c.b}, ${a})` : `rgb(${c.r}, ${c.g}, ${c.b})`,
      hsl: c.a < 1 ? `hsla(${hsl.h}, ${hsl.s}%, ${hsl.l}%, ${a})` : `hsl(${hsl.h}, ${hsl.s}%, ${hsl.l}%)`
    };
  }
  const spec = {
    inputs: [
      { id: 'picker', label: 'Pick a colour', type: 'color', value: '#3554d1' },
      { id: 'text', label: 'Or type a colour (overrides the picker)', type: 'text', value: '' },
      { id: 'steps', label: 'Tints and shades', type: 'select', value: '20', options: [{ value: '0', label: 'Do not show' }, { value: '10', label: 'Every 10%' }, { value: '20', label: 'Every 20%' }, { value: '25', label: 'Every 25%' }] }
    ],
    compute(v) {
      const c = parse(String(v.text || '').trim() || v.picker), f = formats(c), k = rgbToCmyk(c);
      const step = Number(v.steps === undefined ? 0 : v.steps);
      if (![0, 10, 20, 25].includes(step)) L.fail('Choose how many tints and shades to show.');
      const rows = [];
      for (let p = step; step && p < 100; p += step) rows.push([p + '%', formats(mix(c, 255, p)).hex, formats(mix(c, 0, p)).hex]);
      return { items: [{ label: 'HEX', value: f.hex }, { label: 'RGB', value: f.rgb }, { label: 'HSL', value: f.hsl }, { label: 'CMYK', value: `cmyk(${k.c}%, ${k.m}%, ${k.y}%, ${k.k}%)` }], highlightFirst: false,
        table: rows.length ? { caption: 'Tints (mixed with white) and shades (mixed with black)', columns: ['Amount', 'Tint', 'Shade'], rows } : undefined,
        swatch: f.hex.slice(0, 7), text: `--color: ${f.hex};\n--color-rgb: ${c.r}, ${c.g}, ${c.b};` };
    }
  };
  return { meta, spec, parse, formats, rgbToHsl, hslToRgb, rgbToCmyk, mix };
});
