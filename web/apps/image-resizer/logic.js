(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'image-resizer', name: 'Image Resizer', tagline: 'Resize images in the browser',
    features: ['Resize a photo to fit a box, to a set width or height, to exact pixels or by a percentage',
      'Keeps the shape (aspect ratio) unless you choose exact pixels; does not blow small images up unless you allow it',
      'Smooth, sharp results: shrinking averages every source pixel, enlarging blends between pixels',
      'Saves as PNG, JPEG or WebP with a quality setting; transparent parts get a background colour in JPEG',
      'Presets for WhatsApp, Instagram, CNIC and job-form uploads are just sizes: type them in', 'The photo never leaves your browser']
  };

  const MAX_SIDE = 10000;
  const MODES = {
    fit: 'Fit inside a box (keep shape)', width: 'Set the width (height follows)', height: 'Set the height (width follows)',
    percent: 'By percentage', exact: 'Exact width and height (may stretch)'
  };
  const FORMATS = { same: 'Same as the original', 'image/jpeg': 'JPEG (photos, smallest)', 'image/png': 'PNG (sharp edges, transparency)', 'image/webp': 'WebP (small, modern)' };

  /**
   * The new size for an sw × sh image. Exported so the arithmetic can be tested
   * without a browser. Returns { width, height, note }.
   */
  function newSize(sw, sh, o) {
    const mode = L.choice(MODES, o.mode, 'resize mode') && o.mode;
    const side = (v, label) => L.num(v, label, { integer: true, min: 1, max: MAX_SIDE });
    let w, h, note = '';
    if (mode === 'percent') {
      const p = L.num(o.percent, 'percentage', { positive: true, max: 1000 });
      w = Math.max(1, Math.round(sw * p / 100)); h = Math.max(1, Math.round(sh * p / 100));
    } else if (mode === 'width') {
      w = side(o.width, 'width'); h = Math.max(1, Math.round(sh * w / sw));
    } else if (mode === 'height') {
      h = side(o.height, 'height'); w = Math.max(1, Math.round(sw * h / sh));
    } else if (mode === 'exact') {
      w = side(o.width, 'width'); h = side(o.height, 'height');
      if (Math.abs(w / h - sw / sh) / (sw / sh) > 0.01) note = 'The shape changes, so the picture is stretched or squashed. Use "Fit inside a box" or the Image Cropper to keep it natural.';
    } else {
      const bw = side(o.width, 'box width'), bh = side(o.height, 'box height');
      const s = Math.min(bw / sw, bh / sh);
      w = Math.max(1, Math.min(bw, Math.round(sw * s))); h = Math.max(1, Math.min(bh, Math.round(sh * s)));
    }
    if ((w > sw || h > sh) && mode !== 'exact' && !o.enlarge) {
      return { width: sw, height: sh, note: 'The image is already smaller than that, so it is kept at its own size. Tick "Allow enlarging" to make it bigger (it will look softer).' };
    }
    if (w > MAX_SIDE || h > MAX_SIDE) L.fail(`The new size would be ${L.fmt(w, 0)} × ${L.fmt(h, 0)} pixels. Keep each side to ${L.fmt(MAX_SIDE, 0)} pixels or fewer.`);
    if (w * h > L.MAX_IMAGE_PIXELS) L.fail(`The new size would be ${L.fmt(w * h / 1e6, 1)} megapixels. The limit is ${L.MAX_IMAGE_PIXELS / 1e6} megapixels.`);
    if (w > sw || h > sh) note = (note ? note + ' ' : '') + 'Enlarging cannot add detail that was not in the photo, so it will look softer.';
    return { width: w, height: h, note };
  }

  /** The output type: the original's when it is PNG, JPEG or WebP, else PNG. */
  function outputFormat(choice, originalType) {
    L.choice(FORMATS, choice, 'file type');
    if (choice !== 'same') return choice;
    return L.hasOwn(L.IMAGE_FORMATS, originalType) ? originalType : 'image/png';
  }

  const gcd = (a, b) => (b ? gcd(b, a % b) : a);
  const ratioText = (w, h) => { const g = gcd(w, h); return w / g <= 50 && h / g <= 50 ? `${w / g}:${h / g}` : L.fmt(w / h, 3) + ':1'; };

  const spec = {
    inputs: [
      { id: 'img', label: 'Image', type: 'image', help: 'PNG, JPEG, WebP, GIF or BMP. It is read in this browser, not uploaded.' },
      { id: 'mode', label: 'Resize by', type: 'select', value: 'fit', options: Object.keys(MODES).map(k => ({ value: k, label: MODES[k] })) },
      { id: 'width', label: 'Width (pixels)', type: 'number', value: '1280', help: 'Used by every mode except percentage.' },
      { id: 'height', label: 'Height (pixels)', type: 'number', value: '1280', help: 'Ignored by "Set the width".' },
      { id: 'percent', label: 'Percentage', type: 'number', value: '50', help: 'Only for "By percentage": 50 halves each side.' },
      { id: 'enlarge', label: 'Allow enlarging', type: 'checkbox', value: false },
      { id: 'format', label: 'Save as', type: 'select', value: 'same', options: Object.keys(FORMATS).map(k => ({ value: k, label: FORMATS[k] })) },
      { id: 'quality', label: 'Quality for JPEG and WebP (1-100)', type: 'number', value: '90', help: '85-92 looks the same as the original for most photos.' },
      { id: 'background', label: 'Background for transparent parts (JPEG)', type: 'color', value: '#ffffff' }
    ],
    compute(v) {
      const img = L.imageInput(v.img, 'the image');
      const q = L.num(v.quality, 'quality', { integer: true, min: 1, max: 100 });
      const bg = L.parseHexColor(v.background, 'the background colour');
      if (!img) {
        // Show the arithmetic on a typical 12-megapixel phone photo so the settings make sense before choosing a file.
        const s = newSize(4000, 3000, v);
        return { items: [{ label: 'Image', value: 'Choose a photo above to resize it' },
          { label: 'A 4000 × 3000 phone photo would become', value: `${L.fmt(s.width, 0)} × ${L.fmt(s.height, 0)} pixels` },
          { label: 'Works with', value: 'PNG, JPEG, WebP, GIF (first frame) and BMP' }] };
      }
      const s = newSize(img.width, img.height, v);
      const format = outputFormat(v.format === undefined || v.format === '' ? 'same' : v.format, img.type);
      let out = s.width === img.width && s.height === img.height ? img : L.imageResize(img, s.width, s.height);
      const clear = L.imageSeeThrough(img);
      if (format === 'image/jpeg' && clear) out = L.imageFlatten(out, bg);
      const notes = [s.note];
      if (format === 'image/jpeg' && clear) notes.push(`JPEG has no transparency, so the ${L.fmt(clear, 0)} see-through pixels get the background colour ${L.toHex(bg)}.`);
      if (format === 'image/png') notes.push('PNG ignores the quality setting: it is lossless.');
      return {
        image: { width: out.width, height: out.height, data: out.data, format, quality: q / 100, filename: `${(img.name || 'image').replace(/\.[A-Za-z0-9]{1,5}$/, '')}-${out.width}x${out.height}`, caption: 'Resized' },
        items: [
          { label: 'New size', value: `${L.fmt(out.width, 0)} × ${L.fmt(out.height, 0)} pixels` },
          { label: 'Original size', value: `${L.fmt(img.width, 0)} × ${L.fmt(img.height, 0)} pixels${img.size ? ', ' + L.fileSize(img.size) : ''}` },
          { label: 'Scale', value: out.width === img.width ? '100% (unchanged)' : `${L.fmt(out.width / img.width * 100, 1)}% of the width, ${L.fmt(out.height / img.height * 100, 1)}% of the height` },
          { label: 'Shape (aspect ratio)', value: `${ratioText(img.width, img.height)} → ${ratioText(out.width, out.height)}` },
          { label: 'Megapixels', value: `${L.fmt(img.width * img.height / 1e6, 2)} → ${L.fmt(out.width * out.height / 1e6, 2)}` },
          { label: 'Saved as', value: format === 'image/png' ? 'PNG' : `${format === 'image/jpeg' ? 'JPEG' : 'WebP'} at quality ${q}` }
        ],
        note: notes.filter(Boolean).join(' ') + (notes.filter(Boolean).length ? ' ' : '') + 'The file size shows on the Download button.'
      };
    }
  };
  return { meta, spec, newSize, outputFormat, ratioText };
});
