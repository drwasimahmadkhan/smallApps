(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'image-cropper', name: 'Image Cropper', tagline: 'Crop images to common ratios',
    features: ['Crops to square, Instagram portrait 4:5, 16:9, 9:16 status and reels, 4:3, 3:2 prints, passport photo 35 × 45 mm, A4 or your own ratio',
      'Takes the largest area of that shape; move it with focus left-right and up-down, and zoom in to take less',
      'Optional exact output width, for forms that ask for a set pixel size',
      'Shows the crop box in pixels and how much of the photo is kept', 'Saves as PNG, JPEG or WebP in your browser; nothing is uploaded']
  };

  const RATIOS = {
    '1:1': ['Square 1:1 (profile pictures, Instagram)', 1, 1],
    '4:5': ['Portrait 4:5 (Instagram portrait)', 4, 5],
    '16:9': ['Wide 16:9 (YouTube, laptop screens)', 16, 9],
    '9:16': ['Tall 9:16 (WhatsApp status, reels, stories)', 9, 16],
    '4:3': ['4:3 (most phone photos)', 4, 3],
    '3:4': ['3:4 (phone photo, upright)', 3, 4],
    '3:2': ['3:2 (6 × 4 inch print, camera photos)', 3, 2],
    '2:3': ['2:3 (4 × 6 inch print, upright)', 2, 3],
    '35:45': ['Passport photo 35 × 45 mm', 35, 45],
    'a4': ['A4 page upright (210 × 297 mm)', 210, 297],
    'custom': ['Custom ratio (below)', 0, 0]
  };
  const FORMATS = { same: 'Same as the original', 'image/jpeg': 'JPEG', 'image/png': 'PNG', 'image/webp': 'WebP' };

  /** Crop box for a ratio choice: { x, y, width, height, rw, rh }. Focus and zoom as fractions/factors. */
  function cropBox(sw, sh, o) {
    const r = L.choice(RATIOS, o.ratio, 'shape');
    let rw = r[1], rh = r[2];
    if (o.ratio === 'custom') {
      rw = L.num(o.customW, 'the ratio width', { positive: true, max: 10000 });
      rh = L.num(o.customH, 'the ratio height', { positive: true, max: 10000 });
      if (rw / rh > 100 || rh / rw > 100) L.fail('That ratio is too extreme; keep one side at most 100 times the other.');
    }
    const fx = L.num(o.focusX, 'left-right position', { min: 0, max: 100 }) / 100;
    const fy = L.num(o.focusY, 'up-down position', { min: 0, max: 100 }) / 100;
    const zoom = L.num(o.zoom, 'zoom', { min: 100, max: 1000 }) / 100;
    const box = L.coverCrop(sw, sh, rw, rh, fx, fy, zoom);
    return Object.assign(box, { rw, rh });
  }

  const spec = {
    inputs: [
      { id: 'img', label: 'Image', type: 'image', help: 'Read in this browser; it is not uploaded.' },
      { id: 'ratio', label: 'Shape', type: 'select', value: '1:1', options: Object.keys(RATIOS).map(k => ({ value: k, label: RATIOS[k][0] })) },
      { id: 'customW', label: 'Custom ratio width', type: 'number', value: '5' },
      { id: 'customH', label: 'Custom ratio height', type: 'number', value: '7' },
      { id: 'focusX', label: 'Left-right position (0 = left edge, 50 = centre, 100 = right edge)', type: 'number', value: '50' },
      { id: 'focusY', label: 'Up-down position (0 = top, 50 = centre, 100 = bottom)', type: 'number', value: '50', help: 'For faces, 30-40 often works better than the centre.' },
      { id: 'zoom', label: 'Zoom (100 = largest crop, 200 = half as wide)', type: 'number', value: '100' },
      { id: 'outWidth', label: 'Output width in pixels (blank = keep the cropped pixels)', type: 'text', value: '', help: 'Passport forms often ask for 413 × 531 (35 × 45 mm at 300 dpi).' },
      { id: 'format', label: 'Save as', type: 'select', value: 'same', options: Object.keys(FORMATS).map(k => ({ value: k, label: FORMATS[k] })) },
      { id: 'quality', label: 'Quality for JPEG and WebP (1-100)', type: 'number', value: '92' }
    ],
    compute(v) {
      const img = L.imageInput(v.img, 'the image');
      const q = L.num(v.quality, 'quality', { integer: true, min: 1, max: 100 });
      L.choice(FORMATS, v.format, 'file type');
      const outW = String(v.outWidth === undefined ? '' : v.outWidth).trim() === '' ? 0 : L.num(v.outWidth, 'output width', { integer: true, min: 1, max: 10000 });
      if (!img) {
        const b = cropBox(4000, 3000, v);
        return { items: [{ label: 'Image', value: 'Choose a photo above to crop it' },
          { label: 'From a 4000 × 3000 phone photo you would keep', value: `${L.fmt(b.width, 0)} × ${L.fmt(b.height, 0)} pixels at ${b.x}, ${b.y}` },
          { label: 'Shape', value: RATIOS[v.ratio][0] }] };
      }
      const b = cropBox(img.width, img.height, v);
      let out = L.imageCrop(img, b.x, b.y, b.width, b.height);
      const notes = [];
      if (outW) {
        const outH = Math.max(1, Math.round(outW * b.rh / b.rw));
        if (outW * outH > L.MAX_IMAGE_PIXELS) L.fail('That output width makes the image too large; use a smaller width.');
        out = L.imageResize(out, outW, outH);
        if (outW > b.width) notes.push('The output is bigger than the cropped area, so it is enlarged and looks softer.');
      }
      const format = v.format === 'same' ? (L.hasOwn(L.IMAGE_FORMATS, img.type) ? img.type : 'image/png') : v.format;
      if (format === 'image/jpeg' && L.imageSeeThrough(out)) { out = L.imageFlatten(out, [255, 255, 255]); notes.push('JPEG has no transparency, so see-through parts are white.'); }
      if (b.x === 0 && b.y === 0 && b.width === img.width && b.height === img.height) notes.push('The photo already has this shape, so nothing is cut off (zoom in to crop tighter).');
      const kept = b.width * b.height / (img.width * img.height) * 100;
      return {
        image: { width: out.width, height: out.height, data: out.data, format, quality: q / 100, filename: (img.name || 'image').replace(/\.[A-Za-z0-9]{1,5}$/, '') + '-cropped', caption: RATIOS[v.ratio][0] },
        items: [
          { label: 'Cropped size', value: `${L.fmt(out.width, 0)} × ${L.fmt(out.height, 0)} pixels` },
          { label: 'Crop box in the original', value: `${L.fmt(b.width, 0)} × ${L.fmt(b.height, 0)} from left ${L.fmt(b.x, 0)}, top ${L.fmt(b.y, 0)}` },
          { label: 'Original', value: `${L.fmt(img.width, 0)} × ${L.fmt(img.height, 0)} pixels` },
          { label: 'Kept', value: `${L.fmt(kept, kept > 99.95 ? 0 : 1)}% of the photo` },
          { label: 'Ratio', value: v.ratio === 'custom' ? `${L.fmtSmart(b.rw, 3)}:${L.fmtSmart(b.rh, 3)}` : RATIOS[v.ratio][0] }
        ],
        note: notes.concat(['You cannot drag the box here: move it with the two position numbers and check the preview.']).join(' ')
      };
    }
  };
  return { meta, spec, cropBox, RATIOS };
});
