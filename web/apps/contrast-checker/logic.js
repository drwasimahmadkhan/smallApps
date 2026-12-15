(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'contrast-checker', name: 'Contrast Checker', tagline: 'WCAG contrast ratio for text and background',
    features: ['WCAG 2.x contrast ratio', 'Pass/fail for AA and AAA, normal and large text', 'Suggests a darker or lighter text colour that passes'] };
  function rgb(hex, label) {
    const m = /^#?([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(String(hex).trim());
    if (!m) L.fail(`${label} must be a hex colour like #1a1a1a.`);
    let h = m[1]; if (h.length === 3) h = h.split('').map(c => c + c).join('');
    return [0, 2, 4].map(i => parseInt(h.slice(i, i + 2), 16));
  }
  function lum(c) { const [r, g, b] = c.map(v => { v /= 255; return v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }); return 0.2126 * r + 0.7152 * g + 0.0722 * b; }
  function ratio(a, b) { const l1 = lum(a), l2 = lum(b); return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05); }
  function suggest(fg, bg, target) {
    const toward = lum(bg) > 0.18 ? 0 : 255;
    for (let t = 0; t <= 1.0001; t += 0.01) {
      const c = fg.map(v => Math.round(v + (toward - v) * t));
      if (ratio(c, bg) >= target) return '#' + c.map(v => v.toString(16).padStart(2, '0')).join('');
    }
    return null;
  }
  const spec = {
    inputs: [{ id: 'fg', label: 'Text colour', type: 'color', value: '#7a7a7a' }, { id: 'bg', label: 'Background colour', type: 'color', value: '#ffffff' }],
    compute(v) {
      const fg = rgb(v.fg, 'Text colour'), bg = rgb(v.bg, 'Background colour'), r = ratio(fg, bg);
      const pf = t => r >= t ? 'Pass' : 'Fail';
      const items = [{ label: 'Contrast ratio', value: L.fmt(Math.floor(r * 100) / 100) + ' : 1' },
        { label: 'AA normal text (4.5:1)', value: pf(4.5) }, { label: 'AA large text (3:1)', value: pf(3) },
        { label: 'AAA normal text (7:1)', value: pf(7) }, { label: 'AAA large text (4.5:1)', value: pf(4.5) }];
      if (r < 4.5) { const s = suggest(fg, bg, 4.5); if (s) items.push({ label: 'Closest text colour that passes AA', value: s }); }
      return { items, note: 'Large text means at least 24px regular or 19px bold.' };
    }
  };
  return { meta, spec, ratio, rgb, suggest };
});
