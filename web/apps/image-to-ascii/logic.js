(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'image-to-ascii', name: 'Image to ASCII', tagline: 'Convert images to ASCII art',
    features: ['Turns a photo or logo into ASCII art from 20 to 300 characters wide',
      'Four character sets: simple, detailed (70 levels), blocks (░▒▓█) and binary 0/1',
      'Corrects for letters being about twice as tall as wide, so circles stay round',
      'Inverts for light text on a dark background (terminals, code comments)', 'Copy or download as a .txt file; nothing is uploaded']
  };

  // Each set runs from the lightest (most empty) character to the darkest (most ink).
  const SETS = {
    simple: { label: 'Simple (10 levels)', chars: ' .:-=+*#%@' },
    detailed: { label: 'Detailed (70 levels)', chars: ' .\'`^",:;Il!i><~+_-?][}{1)(|\\/tfjrxnuvczXYUJCLQ0OZmwqpdbkhao*#MW&8%B@$' },
    blocks: { label: 'Blocks ░▒▓█', chars: ' ░▒▓█' },
    binary: { label: 'Binary 0 / 1', chars: ' 01' }
  };

  /** Lightness 0-255 of a pixel laid on white (see-through parts count as white). */
  function lightness(r, g, b, a) {
    const y = 0.299 * r + 0.587 * g + 0.114 * b; // Rec. 601 luma, the usual weights for this job
    return y * a / 255 + 255 * (1 - a / 255);
  }

  /** The character for a lightness: dark pixels take dense characters (or light ones when inverted). */
  function charFor(lum, chars, invert) {
    const ink = invert ? lum / 255 : 1 - lum / 255;
    return chars[Math.min(chars.length - 1, Math.round(ink * (chars.length - 1)))];
  }

  /** Rows for cols columns: characters are about twice as tall as wide, so halve the height (aspect 0.5). */
  function rowsFor(w, h, cols, aspect) { return Math.max(1, Math.round(h / w * cols * aspect)); }

  const spec = {
    inputs: [
      { id: 'img', label: 'Image', type: 'image', help: 'Simple shapes and faces with strong light and shade work best.' },
      { id: 'cols', label: 'Width in characters (20-300)', type: 'number', value: '80', help: '80 fits a terminal or a chat message; 120-200 for detail.' },
      { id: 'set', label: 'Characters', type: 'select', value: 'simple', options: Object.keys(SETS).map(k => ({ value: k, label: SETS[k].label })) },
      { id: 'invert', label: 'Invert (light text on a dark background)', type: 'checkbox', value: false },
      { id: 'aspect', label: 'Character shape (height squash, 0.3-1)', type: 'number', value: '0.5', help: '0.5 suits most fonts; raise it if the art looks squashed.' },
      { id: 'contrast', label: 'Contrast boost (%, 0-100)', type: 'number', value: '0', help: 'Stretches the darkest and lightest parts apart for flat photos.' }
    ],
    compute(v) {
      const img = L.imageInput(v.img, 'the image');
      const cols = L.num(v.cols, 'width', { integer: true, min: 20, max: 300 });
      const set = L.choice(SETS, v.set, 'character set');
      const aspect = L.num(v.aspect, 'character shape', { min: 0.3, max: 1 });
      const boost = L.num(v.contrast, 'contrast boost', { min: 0, max: 100 }) / 100;
      const chars = Array.from(set.chars);
      if (!img) {
        // A sample: a dark disc, drawn the same way, so the settings can be tried before choosing a file.
        const n = 40, disc = L.imageNew(n, n, [255, 255, 255, 255]);
        for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) { const d = Math.hypot(x + 0.5 - n / 2, y + 0.5 - n / 2) / (n / 2); if (d < 1) L.setPixel(disc, x, y, [Math.round(255 * d * d), Math.round(255 * d * d), Math.round(255 * d * d), 255]); }
        const r = render(disc, Math.min(cols, 40), chars, !!v.invert, aspect, boost);
        return { items: [{ label: 'Image', value: 'Choose an image above; this is a sample shaded disc' }, { label: 'Size', value: `${r.cols} × ${r.rows} characters` }, { label: 'Characters', value: set.label }], text: r.text };
      }
      const r = render(img, cols, chars, !!v.invert, aspect, boost);
      return {
        items: [
          { label: 'Size', value: `${r.cols} × ${r.rows} characters` },
          { label: 'Characters', value: `${set.label}, from “${chars[0] === ' ' ? 'space' : chars[0]}” (light) to “${chars[chars.length - 1]}” (dark)` },
          { label: 'From', value: `${L.fmt(img.width, 0)} × ${L.fmt(img.height, 0)} pixels, each character about ${L.fmt(img.width / r.cols, 1)} × ${L.fmt(img.height / r.rows, 1)} pixels` }
        ],
        text: r.text, filename: (img.name || 'image').replace(/\.[A-Za-z0-9]{1,5}$/, '') + '-ascii.txt',
        note: 'Paste it where a fixed-width font is used (code blocks, Notepad, terminals); in normal text the columns will not line up.' + (v.invert ? '' : ' On a dark background, tick Invert.')
      };
    }
  };

  function render(img, cols, chars, invert, aspect, boost) {
    let c = Math.min(cols, img.width * 4); // more columns than 4 per pixel adds nothing
    let rows = rowsFor(img.width, img.height, c, aspect);
    if (rows > 300) { c = Math.max(1, Math.round(c * 300 / rows)); rows = 300; } // a very tall image gets fewer columns, not a squashed shape
    const small = L.imageResize(img, c, rows), d = small.data;
    const lums = new Float64Array(c * rows);
    let lo = 255, hi = 0;
    for (let p = 0; p < lums.length; p++) { const i = p * 4; lums[p] = lightness(d[i], d[i + 1], d[i + 2], d[i + 3]); lo = Math.min(lo, lums[p]); hi = Math.max(hi, lums[p]); }
    const lines = [];
    for (let y = 0; y < rows; y++) {
      let line = '';
      for (let x = 0; x < c; x++) {
        let l = lums[y * c + x];
        if (boost > 0 && hi > lo) l = l + boost * ((l - lo) / (hi - lo) * 255 - l); // blend toward the stretched value
        line += charFor(l, chars, invert);
      }
      lines.push(line.replace(/\s+$/, ''));
    }
    return { text: lines.join('\n'), cols: c, rows };
  }

  return { meta, spec, lightness, charFor, rowsFor, render, SETS };
});
