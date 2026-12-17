(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'watermark-adder', name: 'Watermark Adder', tagline: 'Add text watermark to photos',
    features: ['Writes your name, shop name, phone number or "© 2026" on a photo, in any language including Urdu',
      'Place it in a corner, in the centre, or repeat it diagonally across the whole photo (hard to crop out)',
      'Size as a share of the photo width, so it looks the same on small and large photos; opacity, colour and a soft shadow',
      'Handy before sharing product photos, ID copies ("for bank account only") or property pictures',
      'Saves as JPEG or PNG in your browser; the photo is never uploaded']
  };

  const PLACES = {
    'bottom-right': 'Bottom right', 'bottom-left': 'Bottom left', 'top-right': 'Top right', 'top-left': 'Top left',
    center: 'Centre', tiled: 'Repeated diagonally over the whole photo'
  };
  const FORMATS = { 'image/jpeg': 'JPEG (photos)', 'image/png': 'PNG (keeps transparency)' };

  /**
   * Where the watermark text goes. Text size is a share of the image width; the
   * margin is 3% of the shorter side. Text width is estimated at 0.6 of the text size
   * per character (typical for sans-serif) only to space the tiled copies.
   */
  function placement(w, h, text, place, sizePct) {
    const size = Math.max(8, Math.round(w * sizePct / 100));
    const m = Math.round(Math.min(w, h) * 0.03);
    const base = { text, size };
    const corner = {
      'bottom-right': { x: w - m, y: h - m, align: 'right', baseline: 'bottom' },
      'bottom-left': { x: m, y: h - m, align: 'left', baseline: 'bottom' },
      'top-right': { x: w - m, y: m, align: 'right', baseline: 'top' },
      'top-left': { x: m, y: m, align: 'left', baseline: 'top' },
      center: { x: Math.round(w / 2), y: Math.round(h / 2), align: 'center', baseline: 'middle' }
    };
    if (place !== 'tiled') return [Object.assign(base, corner[place])];
    const textW = Array.from(text).length * size * 0.6;
    const stepX = Math.round(textW + size * 2), stepY = Math.round(size * 4);
    const out = [];
    // Rows are staggered by half a step; copies start off the edges so rotated text covers the corners.
    for (let row = 0, y = -stepY; y <= h + stepY; row++, y += stepY) {
      for (let x = (row % 2 ? stepX / 2 : 0) - stepX; x <= w + stepX; x += stepX) {
        out.push(Object.assign({}, base, { x: Math.round(x), y, align: 'center', baseline: 'middle', rotate: -30 }));
        if (out.length > 2000) L.fail('The watermark is too small for this photo to repeat; make the text bigger.');
      }
    }
    return out;
  }

  const spec = {
    inputs: [
      { id: 'img', label: 'Photo', type: 'image', help: 'Read in this browser; it is not uploaded.' },
      { id: 'text', label: 'Watermark text', type: 'text', value: '© My Shop 2026', help: 'Up to 60 characters, any language.' },
      { id: 'place', label: 'Position', type: 'select', value: 'bottom-right', options: Object.keys(PLACES).map(k => ({ value: k, label: PLACES[k] })) },
      { id: 'size', label: 'Text size (% of the photo width, 1-20)', type: 'number', value: '4' },
      { id: 'opacity', label: 'Opacity (%, 5-100)', type: 'number', value: '60', help: '30-60 is visible but lets the photo show through.' },
      { id: 'colour', label: 'Text colour', type: 'color', value: '#ffffff' },
      { id: 'shadow', label: 'Soft shadow (readable on light parts)', type: 'checkbox', value: true },
      { id: 'format', label: 'Save as', type: 'select', value: 'image/jpeg', options: Object.keys(FORMATS).map(k => ({ value: k, label: FORMATS[k] })) },
      { id: 'quality', label: 'JPEG quality (1-100)', type: 'number', value: '92' }
    ],
    compute(v) {
      const img = L.imageInput(v.img, 'the photo');
      const text = String(v.text || '').trim();
      if (!text) L.fail('Type the watermark text, for example your name or shop name.');
      if (Array.from(text).length > 60) L.fail('Keep the watermark to 60 characters or fewer.');
      const place = L.choice(PLACES, v.place, 'position') && v.place;
      const sizePct = L.num(v.size, 'text size', { min: 1, max: 20 });
      const opacity = L.num(v.opacity, 'opacity', { min: 5, max: 100 }) / 100;
      const colour = L.toHex(L.parseHexColor(v.colour, 'the text colour'));
      const format = L.choice(FORMATS, v.format, 'file type') && v.format;
      const q = L.num(v.quality, 'quality', { integer: true, min: 1, max: 100 });
      if (!img) {
        const p = placement(4000, 3000, text, place, sizePct);
        return { items: [{ label: 'Photo', value: 'Choose a photo above to add the watermark' },
          { label: 'On a 4000 × 3000 photo the text would be', value: `${p[0].size} pixels tall` + (p.length > 1 ? `, repeated ${p.length} times` : '') },
          { label: 'Position', value: PLACES[place] }] };
      }
      const labels = placement(img.width, img.height, text, place, sizePct).map(l => Object.assign(l, { color: colour, opacity, bold: true, shadow: !!v.shadow }));
      const out = format === 'image/jpeg' && L.imageSeeThrough(img) ? L.imageFlatten(img, [255, 255, 255]) : img;
      const longest = Array.from(text).length * labels[0].size * 0.6;
      const notes = [];
      if (place !== 'tiled' && longest > img.width * 0.94) notes.push('The text looks wider than the photo; lower the text size so it is not cut off.');
      if (opacity < 0.2) notes.push('At this opacity the watermark is easy to miss.');
      return {
        image: { width: out.width, height: out.height, data: out.data, labels, format, quality: q / 100, filename: (img.name || 'photo').replace(/\.[A-Za-z0-9]{1,5}$/, '') + '-watermarked', caption: PLACES[place] },
        items: [
          { label: 'Watermark', value: `“${text}”` },
          { label: 'Text size', value: `${labels[0].size} pixels (${L.fmtSmart(sizePct, 2)}% of ${L.fmt(img.width, 0)})` },
          { label: 'Position', value: place === 'tiled' ? `${labels.length} copies at 30°` : `${PLACES[place]}, ${Math.round(Math.min(img.width, img.height) * 0.03)} pixels from the edge` },
          { label: 'Opacity', value: `${L.fmt(opacity * 100, 0)}%` }
        ],
        note: notes.concat(['A visible watermark discourages copying but can be removed by a determined editor; keep your original photo.']).join(' ')
      };
    }
  };
  return { meta, spec, placement };
});
