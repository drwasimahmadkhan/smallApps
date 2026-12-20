(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'contrast-checker', name: 'Contrast Checker', tagline: 'WCAG contrast ratio for text and background',
    features: ['WCAG 2.x contrast ratio', 'Pass/fail for AA and AAA, normal and large text', 'Suggests a darker or lighter text colour that passes'] };
  function rgb(hex, label) {
    if (hex === undefined || hex === null || String(hex).trim() === '') L.fail(`${label} is empty: enter a hex colour like #1a1a1a.`);
    const m = /^#?([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(String(hex).trim());
    if (!m) L.fail(`${label} must be a hex colour like #1a1a1a.`);
    let h = m[1]; if (h.length === 3) h = h.split('').map(c => c + c).join('');
    return [0, 2, 4].map(i => parseInt(h.slice(i, i + 2), 16));
  }
  function lum(c) { const [r, g, b] = c.map(v => { v /= 255; return v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }); return 0.2126 * r + 0.7152 * g + 0.0722 * b; }
  function ratio(a, b) { const l1 = lum(a), l2 = lum(b); return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05); }
  const hex = c => '#' + c.map(v => v.toString(16).padStart(2, '0')).join('');
  /** Nearest text colour (moving toward black or white, whichever needs the smaller change) that reaches the target ratio. */
  function suggest(fg, bg, target) {
    let best = null;
    [0, 255].forEach(toward => {
      for (let i = 0; i <= 100; i++) {
        const c = fg.map(v => Math.round(v + (toward - v) * i / 100));
        if (ratio(c, bg) >= target) { if (!best || i < best.i) best = { i, c }; break; }
      }
    });
    return best ? hex(best.c) : null;
  }
  const spec = {
    inputs: [
      { id: 'fg', label: 'Text colour', type: 'color', value: '#7a7a7a' },
      { id: 'bg', label: 'Background colour', type: 'color', value: '#ffffff' },
      { id: 'size', label: 'Your text is', type: 'select', value: 'normal', options: [{ value: 'normal', label: 'Normal (under 24px, or under 19px bold)' }, { value: 'large', label: 'Large (24px+, or 19px+ bold)' }] }
    ],
    compute(v) {
      const size = v.size === undefined || v.size === '' ? 'normal' : v.size;
      L.choice({ normal: 1, large: 1 }, size, 'text size (normal or large text)');
      const fg = rgb(v.fg, 'Text colour'), bg = rgb(v.bg, 'Background colour'), r = ratio(fg, bg);
      const pf = t => r >= t ? 'Pass' : 'Fail';
      const aa = size === 'large' ? 3 : 4.5, aaa = size === 'large' ? 4.5 : 7;
      const verdict = r >= aaa ? 'Passes AA and AAA' : r >= aa ? 'Passes AA, fails AAA' : 'Fails AA: hard to read for many people';
      const items = [{ label: 'Contrast ratio', value: L.fmt(Math.floor(r * 100) / 100) + ' : 1' },
        { label: 'For ' + size + ' text', value: verdict },
        { label: 'AA normal text (4.5:1)', value: pf(4.5) }, { label: 'AA large text (3:1)', value: pf(3) },
        { label: 'AAA normal text (7:1)', value: pf(7) }, { label: 'AAA large text (4.5:1)', value: pf(4.5) }];
      if (r < aa) { const s = suggest(fg, bg, aa); items.push({ label: 'Closest text colour that passes AA', value: s || 'None: change the background' }); }
      if (r < aaa) { const s = suggest(fg, bg, aaa); if (s) items.push({ label: 'Closest text colour that passes AAA', value: s }); }
      return { items, note: 'Large text means at least 24px regular or 19px bold. The ratio is rounded down so a colour shown as passing really does pass.' };
    }
  };
  return { meta, spec, ratio, rgb, suggest, lum };
});
