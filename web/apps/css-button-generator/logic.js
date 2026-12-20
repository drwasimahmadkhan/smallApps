(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'css-button-generator', name: 'CSS Button Generator', tagline: 'Design buttons and copy CSS',
    features: ['Colours, padding, rounded corners, border, font size, weight and shadow', 'Live preview of the button; hover over the result to see the hover colour',
      'Hover colour worked out for you, plus a visible keyboard focus outline', 'Checks the text contrast (WCAG 2) and whether the button is tall enough to tap on a phone',
      'Copy-ready CSS and HTML with your own class name']
  };

  function parseHex(s, label) {
    const m = /^#?([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(String(s === undefined || s === null ? '' : s).trim());
    if (!m) L.fail(`Choose a colour for ${label}, or type a hex code like #1e88e5.`);
    const h = m[1].length === 3 ? m[1].replace(/./g, c => c + c) : m[1];
    return [0, 2, 4].map(i => parseInt(h.slice(i, i + 2), 16));
  }
  const hex = rgb => '#' + rgb.map(x => Math.round(Math.min(255, Math.max(0, x))).toString(16).padStart(2, '0')).join('');
  function luminance(rgb) {
    const [r, g, b] = rgb.map(x => { const c = Math.round(x) / 255; return c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4); });
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  }
  function contrast(a, b) { const x = luminance(a), y = luminance(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); }
  /** Mixes a colour toward black (amount > 0) or white (amount < 0) by |amount| percent. */
  function shade(rgb, amount) { const t = Math.abs(amount) / 100; return rgb.map(c => (amount >= 0 ? c * (1 - t) : c + (255 - c) * t)); }

  /** Text safe inside a CSS string: everything but letters, digits and spaces as a 6-digit escape. */
  function cssString(s) { return '"' + [...s].map(ch => (/[A-Za-z0-9 ]/.test(ch) ? ch : '\\' + ch.codePointAt(0).toString(16).padStart(6, '0'))).join('') + '"'; }
  function htmlText(s) { return s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;'); }

  function buttonCss(o) {
    return [
      `.${o.cls} {`,
      '  display: inline-block;',
      `  padding: ${o.py}px ${o.px}px;`,
      `  font-size: ${o.fs}px;`,
      `  font-weight: ${o.bold ? 600 : 400};`,
      '  line-height: 1.2;',
      `  color: ${o.fg};`,
      `  background-color: ${o.bg};`,
      `  border: ${o.bw ? `${o.bw}px solid ${o.bc}` : '0'};`,
      `  border-radius: ${o.radius}px;`,
      o.shadow ? '  box-shadow: 0 2px 6px rgba(0, 0, 0, 0.2);' : null,
      '  cursor: pointer;',
      '  text-decoration: none;',
      '  transition: background-color 0.15s ease;',
      '}',
      `.${o.cls}:hover { background-color: ${o.hover}; }`,
      `.${o.cls}:focus-visible { outline: 3px solid ${o.focus}; outline-offset: 2px; }`,
      `.${o.cls}:active { transform: translateY(1px); }`
    ].filter(x => x !== null).join('\n');
  }

  function showPreview(css) {
    if (typeof document === 'undefined' || !document.head) return;
    let s = document.getElementById('button-preview-style');
    if (!s) { s = document.createElement('style'); s.id = 'button-preview-style'; document.head.appendChild(s); }
    s.textContent = css;
  }

  const spec = {
    inputs: [
      { id: 'label', label: 'Button text', type: 'text', value: 'Order now' },
      { id: 'cls', label: 'CSS class name', type: 'text', value: 'btn' },
      { id: 'bg', label: 'Background colour', type: 'color', value: '#1565c0' },
      { id: 'fg', label: 'Text colour', type: 'color', value: '#ffffff' },
      { id: 'fs', label: 'Font size (px)', type: 'number', value: '16' },
      { id: 'py', label: 'Padding top and bottom (px)', type: 'number', value: '14' },
      { id: 'px', label: 'Padding left and right (px)', type: 'number', value: '24' },
      { id: 'radius', label: 'Corner radius (px)', type: 'number', value: '8', help: 'A large number (like 999) gives a pill shape.' },
      { id: 'bw', label: 'Border width (px)', type: 'number', value: '0' },
      { id: 'bc', label: 'Border colour', type: 'color', value: '#0d47a1' },
      { id: 'hover', label: 'Hover: darken by (%)', type: 'number', value: '10', help: 'Use a negative number to lighten instead.' },
      { id: 'bold', label: 'Bold text', type: 'checkbox', value: true },
      { id: 'shadow', label: 'Soft shadow', type: 'checkbox', value: true }
    ],
    compute(v) {
      showPreview('');
      const label = String(v.label === undefined || v.label === null ? '' : v.label).trim();
      if (!label) L.fail('Type the button text.');
      if ([...label].length > 40) L.fail('Keep the button text to 40 characters or fewer: buttons should be short.');
      const cls = String(v.cls === undefined || v.cls === null ? '' : v.cls).trim();
      if (!/^[A-Za-z_][\w-]{0,39}$/.test(cls)) L.fail('The class name must start with a letter or _ and use only letters, digits, - and _.');
      const bg = parseHex(v.bg, 'the background'), fg = parseHex(v.fg, 'the text'), bc = parseHex(v.bc, 'the border');
      const n = (x, name, o) => L.num(x, name, o);
      const fs = n(v.fs, 'Font size', { min: 8, max: 72 }), py = n(v.py, 'Padding top and bottom', { min: 0, max: 100 }), px = n(v.px, 'Padding left and right', { min: 0, max: 200 });
      const radius = n(v.radius, 'Corner radius', { min: 0, max: 9999 }), bw = n(v.bw, 'Border width', { min: 0, max: 20 }), dark = n(v.hover, 'Hover darken', { min: -100, max: 100 });
      const hoverRgb = shade(bg, dark);
      const o = { cls, fs, py, px, radius, bw, bold: v.bold !== false, shadow: !!v.shadow, fg: hex(fg), bg: hex(bg), bc: hex(bc), hover: hex(hoverRgb), focus: hex(shade(bg, 25)) };
      const css = buttonCss(o);
      const ratio = contrast(fg, bg), hoverRatio = contrast(fg, hoverRgb);
      const large = fs >= 24 || (o.bold && fs >= 18.66);
      const need = large ? 3 : 4.5;
      const height = fs * 1.2 + 2 * py + 2 * bw;
      const verdict = r => (r >= 7 ? 'AAA' : r >= need ? 'AA' : 'fails AA');
      const base = `display:inline-block;padding:${py}px ${px}px;font-size:${fs}px;font-weight:${o.bold ? 600 : 400};line-height:1.2;color:${o.fg};background-color:${o.bg};border:${bw ? `${bw}px solid ${o.bc}` : '0'};border-radius:${radius}px;${o.shadow ? 'box-shadow:0 2px 6px rgba(0,0,0,.2);' : ''}font-family:system-ui,sans-serif;margin:4px 0 16px;transition:background-color .15s ease;`;
      showPreview(`.sa-results::before{content:${cssString(label)};${base}}.sa-results:hover::before{background-color:${o.hover};}`);
      const notes = [];
      if (ratio < need) notes.push(`The text contrast is ${L.fmt(ratio, 2)}:1, below the ${need}:1 WCAG AA minimum for ${large ? 'large' : 'normal'} text: many people will struggle to read it. Darken the background or change the text colour.`);
      if (hoverRatio < need && ratio >= need) notes.push('The hover colour lowers the contrast below the minimum; darken instead of lightening, or by less.');
      if (height < 44) notes.push(`At about ${L.fmt(height, 0)}px tall the button is below the 44px often advised for fingers on phones; add padding.`);
      if (Math.abs(dark) < 4) notes.push('A hover change under 4% is hard to notice.');
      return {
        items: [
          { label: 'Text contrast', value: `${L.fmt(ratio, 2)}:1 (${verdict(ratio)} for ${large ? 'large' : 'normal'} text)`, highlight: ratio < need },
          { label: 'Hover background', value: `${o.hover} (contrast ${L.fmt(hoverRatio, 2)}:1)` },
          { label: 'Height', value: `about ${L.fmt(height, 1)}px (font size × 1.2 line height + padding + border)` },
          { label: 'Shape', value: radius * 2 >= height ? 'pill (fully rounded ends)' : radius === 0 ? 'square corners' : `rounded corners, ${radius}px` }
        ],
        text: `${css}\n\n<!-- HTML -->\n<button type="button" class="${cls}">${htmlText(label)}</button>`,
        note: (notes.join(' ') + ' The preview is drawn above the results with this CSS; hover over the result box to see the hover colour. Use <a class="' + cls + '"> for links that look like buttons.').trim()
      };
    }
  };
  return { meta, spec, contrast, shade, hex, cssString, buttonCss };
});
