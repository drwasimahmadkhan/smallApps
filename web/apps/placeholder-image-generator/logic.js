(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'placeholder-image-generator', name: 'Placeholder Image Generator', tagline: 'Custom size placeholder images',
    features: ['Makes a placeholder image of any size up to 8000 × 8000 pixels, for website mock-ups, app layouts and print drafts',
      'Your own background and text colours; the text defaults to the size, like "1200 × 628"',
      'Saves as PNG, JPEG, WebP, or a tiny SVG whose code you can paste straight into HTML',
      'Shows the shape as a ratio (16:9, 4:3) and warns when the text colour is hard to read on the background', 'Works offline; nothing is sent anywhere']
  };

  const FORMATS = { 'image/png': 'PNG', 'image/jpeg': 'JPEG', 'image/webp': 'WebP', svg: 'SVG (vector, smallest)' };
  const MAX_SIDE = 8000;

  const gcd = (a, b) => (b ? gcd(b, a % b) : a);
  function ratio(w, h) { const g = gcd(w, h); return w / g <= 100 && h / g <= 100 ? `${w / g}:${h / g}` : `${L.fmt(w / h, 2)}:1`; }

  /** Text size: a quarter of the height, but small enough that the text (about 0.6 em per character) fills at most 90% of the width. */
  function fontSize(w, h, text) {
    const chars = Math.max(1, Array.from(text).length);
    return Math.max(8, Math.round(Math.min(h * 0.25, w * 0.9 / (0.6 * chars))));
  }

  /** WCAG 2 contrast ratio of two [r, g, b] colours (1 to 21). */
  function contrast(a, b) {
    const lum = c => { const s = c.map(v => { v /= 255; return v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }); return 0.2126 * s[0] + 0.7152 * s[1] + 0.0722 * s[2]; };
    const la = lum(a), lb = lum(b);
    return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05);
  }

  const xml = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

  function svgOf(w, h, bg, fg, text, size) {
    return `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}">` +
      `<rect width="${w}" height="${h}" fill="${bg}"/>` +
      (text ? `<text x="${w / 2}" y="${h / 2}" fill="${fg}" font-family="sans-serif" font-size="${size}" font-weight="bold" text-anchor="middle" dominant-baseline="central">${xml(text)}</text>` : '') +
      '</svg>';
  }

  const spec = {
    inputs: [
      { id: 'width', label: 'Width (pixels)', type: 'number', value: '1200' },
      { id: 'height', label: 'Height (pixels)', type: 'number', value: '628', help: '1200 × 628 is the usual link-preview (Open Graph) size.' },
      { id: 'background', label: 'Background colour', type: 'color', value: '#cbd5e1' },
      { id: 'textColour', label: 'Text colour', type: 'color', value: '#334155' },
      { id: 'text', label: 'Text (blank = the size)', type: 'text', value: '', help: 'Up to 40 characters, any language.' },
      { id: 'format', label: 'File type', type: 'select', value: 'image/png', options: Object.keys(FORMATS).map(k => ({ value: k, label: FORMATS[k] })) }
    ],
    compute(v) {
      const w = L.num(v.width, 'width', { integer: true, min: 1, max: MAX_SIDE });
      const h = L.num(v.height, 'height', { integer: true, min: 1, max: MAX_SIDE });
      if (w * h > L.MAX_IMAGE_PIXELS) L.fail(`${L.fmt(w, 0)} × ${L.fmt(h, 0)} is ${L.fmt(w * h / 1e6, 1)} megapixels; the limit is ${L.MAX_IMAGE_PIXELS / 1e6}.`);
      const bgRgb = L.parseHexColor(v.background, 'the background colour');
      const fgRgb = L.parseHexColor(v.textColour, 'the text colour');
      const format = L.choice(FORMATS, v.format, 'file type') && v.format;
      const typed = String(v.text === undefined || v.text === null ? '' : v.text).trim();
      if (Array.from(typed).length > 40) L.fail('Keep the text to 40 characters or fewer.');
      const text = typed || `${w} × ${h}`;
      const size = fontSize(w, h, text);
      const bg = L.toHex(bgRgb), fg = L.toHex(fgRgb);
      const cr = contrast(bgRgb, fgRgb);
      const showText = size <= h; // a 5-pixel-high image has no room for words
      const items = [
        { label: 'Size', value: `${L.fmt(w, 0)} × ${L.fmt(h, 0)} pixels` },
        { label: 'Shape', value: ratio(w, h) + (w === h ? ' (square)' : w > h ? ' (landscape)' : ' (portrait)') },
        { label: 'Megapixels', value: L.fmt(w * h / 1e6, 2) },
        { label: 'Text', value: showText ? `“${text}” at ${size} px` : 'none (too small for text)' },
        { label: 'Text contrast', value: `${L.fmt(cr, 1)}:1 ${cr >= 4.5 ? '(easy to read)' : cr >= 3 ? '(readable when large)' : '(hard to read)'}` }
      ];
      const name = `placeholder-${w}x${h}`;
      if (format === 'svg') {
        const svg = svgOf(w, h, bg, fg, showText ? text : '', size);
        return { svg, svgFilename: name + '.svg', svgAlt: `Placeholder ${w} × ${h}`, items, text: svg, filename: name + '.svg', mime: 'image/svg+xml',
          note: 'Paste the SVG code straight into a web page, or download the file. It stays sharp at any size.' };
      }
      const img = L.imageNew(w, h, bgRgb.concat(255));
      return {
        image: { width: w, height: h, data: img.data, format, quality: 0.92, filename: name, caption: 'Placeholder',
          labels: showText ? [{ text, x: w / 2, y: h / 2, size, color: fg, bold: true, align: 'center', baseline: 'middle' }] : [] },
        items,
        note: cr < 3 ? 'The text colour is too close to the background to read easily; pick a darker or lighter one.' : ''
      };
    }
  };
  return { meta, spec, fontSize, contrast, ratio, svgOf };
});
