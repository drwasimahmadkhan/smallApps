(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'color-palette-generator', name: 'Color Palette Generator', tagline: 'Harmonious palettes from a base colour',
    features: ['Complementary, analogous, triadic, split-complementary, square and monochromatic palettes from one colour', 'HEX, RGB and HSL for every colour, with the text colour (black or white) that reads best on it and its WCAG contrast ratio',
      'Shows the whole palette as swatches', 'Copy as CSS variables, SCSS variables or JSON, or download the palette as an SVG swatch sheet']
  };

  const HARMONIES = {
    complementary: ['Complementary (opposite)', [0, 180]],
    analogous: ['Analogous (neighbours)', [-30, 0, 30]],
    triadic: ['Triadic (three evenly spaced)', [0, 120, 240]],
    split: ['Split-complementary', [0, 150, 210]],
    square: ['Square (four evenly spaced)', [0, 90, 180, 270]],
    mono: ['Monochromatic (lighter and darker)', null]
  };
  const FORMATS = { css: 'CSS variables', scss: 'SCSS variables', json: 'JSON', svg: 'SVG swatch sheet (download)' };

  function parseHex(s) {
    const m = /^#?([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(String(s === undefined || s === null ? '' : s).trim());
    if (!m) L.fail('Choose a base colour, or type it as a hex code like #1e88e5.');
    const h = m[1].length === 3 ? m[1].replace(/./g, c => c + c) : m[1];
    return [0, 2, 4].map(i => parseInt(h.slice(i, i + 2), 16));
  }
  const hex = rgb => '#' + rgb.map(x => Math.round(Math.min(255, Math.max(0, x))).toString(16).padStart(2, '0')).join('');

  function rgbToHsl([r, g, b]) {
    r /= 255; g /= 255; b /= 255;
    const max = Math.max(r, g, b), min = Math.min(r, g, b), l = (max + min) / 2, d = max - min;
    let h = 0, s = 0;
    if (d) {
      s = d / (1 - Math.abs(2 * l - 1));
      h = max === r ? ((g - b) / d) % 6 : max === g ? (b - r) / d + 2 : (r - g) / d + 4;
      h = (h * 60 + 360) % 360;
    }
    return [h, s * 100, l * 100];
  }
  function hslToRgb(h, s, l) {
    s /= 100; l /= 100;
    const a = s * Math.min(l, 1 - l), k = n => (n + h / 30) % 12;
    return [0, 8, 4].map(n => 255 * (l - a * Math.max(-1, Math.min(k(n) - 3, 9 - k(n), 1))));
  }

  /** WCAG 2 relative luminance of an sRGB colour. */
  function luminance(rgb) {
    const [r, g, b] = rgb.map(x => { const c = Math.round(x) / 255; return c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4); });
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  }
  function contrast(a, b) { const x = luminance(a), y = luminance(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); }

  /** The palette: [{ name, rgb }] for a harmony. */
  function palette(rgb, harmony) {
    const [h, s, l] = rgbToHsl(rgb);
    const def = L.choice(HARMONIES, harmony, 'palette type');
    if (!def[1]) {
      // Monochromatic: same hue and saturation, lightness spread evenly around the base.
      const steps = [-30, -15, 0, 15, 30];
      return steps.map(d => {
        const nl = Math.min(95, Math.max(5, l + d));
        return { name: d === 0 ? 'base' : d < 0 ? `darker ${-d}%` : `lighter ${d}%`, rgb: d === 0 ? rgb : hslToRgb(h, s, nl) };
      });
    }
    return def[1].map(d => ({ name: d === 0 ? 'base' : `${d > 0 ? '+' : ''}${d}°`, rgb: d === 0 ? rgb : hslToRgb((h + d + 360) % 360, s, l) }));
  }

  function svgSheet(cols, w) {
    const sw = w || 120, H = 150;
    const parts = cols.map((c, i) => `<rect x="${i * sw}" y="0" width="${sw}" height="110" fill="${c.hex}"/><text x="${i * sw + sw / 2}" y="132" font-family="monospace" font-size="15" text-anchor="middle" fill="#222">${c.hex}</text>`);
    return `<svg xmlns="http://www.w3.org/2000/svg" width="${cols.length * sw}" height="${H}" viewBox="0 0 ${cols.length * sw} ${H}"><rect width="100%" height="100%" fill="#fff"/>${parts.join('')}</svg>`;
  }
  function showPreview(svg) {
    if (typeof document === 'undefined' || !document.head) return;
    let s = document.getElementById('palette-preview-style');
    if (!s) { s = document.createElement('style'); s.id = 'palette-preview-style'; document.head.appendChild(s); }
    s.textContent = svg ? `.sa-results::before{content:url("data:image/svg+xml,${encodeURIComponent(svg)}");display:block;margin:0 0 14px;max-width:100%;overflow:hidden;}` : '';
  }

  const spec = {
    inputs: [
      { id: 'base', label: 'Base colour', type: 'color', value: '#1e88e5' },
      { id: 'harmony', label: 'Palette type', type: 'select', value: 'triadic', options: Object.keys(HARMONIES).map(k => ({ value: k, label: HARMONIES[k][0] })) },
      { id: 'format', label: 'Copy as', type: 'select', value: 'css', options: Object.keys(FORMATS).map(k => ({ value: k, label: FORMATS[k] })) },
      { id: 'prefix', label: 'Variable name', type: 'text', value: 'brand', help: 'Used in the CSS, SCSS and JSON names (letters, digits and dashes).' }
    ],
    compute(v) {
      showPreview('');
      const base = parseHex(v.base);
      const harmony = v.harmony === undefined || v.harmony === '' ? 'triadic' : v.harmony;
      const format = v.format === undefined || v.format === '' ? 'css' : v.format;
      L.choice(FORMATS, format, 'output format');
      const prefix = String(v.prefix === undefined || v.prefix === null ? '' : v.prefix).trim() || 'color';
      if (!/^[a-z][a-z0-9-]{0,30}$/i.test(prefix)) L.fail('The variable name must start with a letter and use only letters, digits and dashes (up to 31 characters).');
      const cols = palette(base, harmony).map((c, i) => {
        const h = hex(c.rgb), rgb = parseHex(h), hsl = rgbToHsl(rgb);
        const onWhite = contrast(rgb, [255, 255, 255]), onBlack = contrast(rgb, [0, 0, 0]);
        return { i: i + 1, name: c.name, hex: h, rgb, hsl, onWhite, onBlack, text: onBlack >= onWhite ? 'black' : 'white' };
      });
      const names = cols.map(c => `${prefix}-${c.i}`);
      let text;
      if (format === 'css') text = `:root {\n${cols.map((c, i) => `  --${names[i]}: ${c.hex};`).join('\n')}\n}`;
      else if (format === 'scss') text = cols.map((c, i) => `$${names[i]}: ${c.hex};`).join('\n');
      else if (format === 'json') text = JSON.stringify(Object.fromEntries(cols.map((c, i) => [names[i], c.hex])), null, 2);
      else text = svgSheet(cols);
      showPreview(svgSheet(cols, Math.min(120, Math.floor(560 / cols.length))));
      const wcag = r => (r >= 7 ? 'AAA' : r >= 4.5 ? 'AA' : r >= 3 ? 'AA large text only' : 'fails');
      return {
        swatch: cols.find(c => c.name === 'base').hex,
        items: cols.map(c => ({ label: `${c.i}. ${c.name}`, value: `${c.hex}  ·  rgb(${c.rgb.join(', ')})  ·  hsl(${Math.round(c.hsl[0]) % 360}, ${Math.round(c.hsl[1])}%, ${Math.round(c.hsl[2])}%)` })),
        table: { caption: 'Text on each colour (WCAG 2 contrast)', columns: ['#', 'Colour', 'Best text', 'Contrast with white', 'Contrast with black', 'Best text passes'],
          rows: cols.map(c => [c.i, c.hex, c.text, L.fmt(c.onWhite, 2) + ':1', L.fmt(c.onBlack, 2) + ':1', wcag(Math.max(c.onWhite, c.onBlack))]) },
        text, filename: format === 'svg' ? 'palette.svg' : undefined, mime: format === 'svg' ? 'image/svg+xml' : undefined,
        note: (rgbToHsl(base)[1] < 5 && harmony !== 'mono' ? 'This base is grey, which has no hue to turn, so the colours come out (almost) the same: choose a coloured base or the monochromatic palette. ' : '') + 'Hues are turned on the HSL colour wheel, keeping the base colour\'s saturation and lightness. Very light or very dark bases give muted palettes; pick a mid-tone base for the most colourful result. Contrast ratios follow WCAG 2 (4.5:1 for normal text).'
      };
    }
  };
  return { meta, spec, palette, parseHex, hex, rgbToHsl, hslToRgb, contrast, luminance };
});
