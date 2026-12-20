(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'image-compressor', name: 'Image Compressor', tagline: 'Shrink JPEG and PNG size locally',
    features: ['Makes photos smaller to send on WhatsApp or email, or to fit upload limits on job, university and government forms',
      'Three levers: JPEG or WebP quality, a smaller longest side, and fewer colours for PNG screenshots and logos',
      'Shows the new file size and how much smaller it is than the original before you download',
      'Optional target size in KB: suggests the settings most likely to get under it', 'Everything happens in your browser; the photo is never uploaded']
  };

  const FORMATS = { 'image/jpeg': 'JPEG (photos)', 'image/webp': 'WebP (smaller, newer phones and browsers)', 'image/png': 'PNG (screenshots, logos, transparency)' };
  const COLOURS = { off: 'Keep all colours', '32': '32 shades per channel (hard to see)', '16': '16 shades per channel (smaller)', '8': '8 shades per channel (posterised, smallest)' };

  /** Rounds each colour channel to `levels` evenly spaced shades (0 and 255 included); alpha is kept. */
  function posterize(img, levels) {
    const step = 255 / (levels - 1), d = img.data, out = new Uint8ClampedArray(d.length);
    for (let i = 0; i < d.length; i += 4) {
      out[i] = Math.round(Math.round(d[i] / step) * step); out[i + 1] = Math.round(Math.round(d[i + 1] / step) * step);
      out[i + 2] = Math.round(Math.round(d[i + 2] / step) * step); out[i + 3] = d[i + 3];
    }
    return { width: img.width, height: img.height, data: out };
  }

  /** The size after limiting the longest side to maxSide (never enlarging). */
  function limitSide(w, h, maxSide) {
    const long = Math.max(w, h);
    if (!maxSide || long <= maxSide) return { width: w, height: h };
    const s = maxSide / long;
    return { width: Math.max(1, Math.round(w * s)), height: Math.max(1, Math.round(h * s)) };
  }

  /**
   * Settings likely to reach a target size. JPEG at quality 75-85 typically needs
   * about 1.5-2.5 bits per pixel for a photo (a rule of thumb, not a promise), so we
   * aim at 2 bits per pixel and shrink the longest side until the pixels fit.
   */
  function suggestForTarget(w, h, targetKB) {
    const bits = targetKB * 1024 * 8;
    const maxPixels = bits / 2;
    if (w * h <= maxPixels) return { maxSide: 0, quality: 80, pixels: w * h };
    const s = Math.sqrt(maxPixels / (w * h));
    const side = Math.max(16, Math.floor(Math.max(w, h) * s));
    return { maxSide: side, quality: 75, pixels: Math.round(w * s) * Math.round(h * s) };
  }

  /** Blank means "not set" (0); anything typed must be a valid number. */
  function optional(value, label, opts) {
    return value === undefined || value === null || String(value).trim() === '' ? 0 : L.num(value, label, opts);
  }

  const spec = {
    inputs: [
      { id: 'img', label: 'Image', type: 'image', help: 'Read in this browser; it is not uploaded.' },
      { id: 'format', label: 'Save as', type: 'select', value: 'image/jpeg', options: Object.keys(FORMATS).map(k => ({ value: k, label: FORMATS[k] })) },
      { id: 'quality', label: 'Quality (1-100, JPEG and WebP)', type: 'number', value: '75', help: '70-80 is a good balance for photos; below 50 shows blocks.' },
      { id: 'maxSide', label: 'Longest side at most (pixels, blank = keep)', type: 'text', value: '1920', help: '1920 is plenty for phones and WhatsApp; 1280 for email.' },
      { id: 'colours', label: 'Fewer colours (PNG only)', type: 'select', value: 'off', options: Object.keys(COLOURS).map(k => ({ value: k, label: COLOURS[k] })) },
      { id: 'target', label: 'Target size in KB (optional)', type: 'text', value: '', help: 'For forms with a limit like "under 200 KB": lowers the longest side and quality to suit it (a rule of thumb; check the size on the Download button).' },
      { id: 'background', label: 'Background for transparent parts (JPEG)', type: 'color', value: '#ffffff' }
    ],
    compute(v) {
      const img = L.imageInput(v.img, 'the image');
      const format = L.choice(FORMATS, v.format, 'file type') && v.format;
      let quality = L.num(v.quality, 'quality', { integer: true, min: 1, max: 100 });
      let maxSide = optional(v.maxSide, 'the longest side', { integer: true, min: 16, max: 10000 });
      const colours = L.choice(COLOURS, v.colours === undefined || v.colours === '' ? 'off' : v.colours, 'colour setting') && (v.colours || 'off');
      const target = optional(v.target, 'the target size', { min: 5, max: 50000 });
      const bg = L.parseHexColor(v.background, 'the background colour');
      if (!img) {
        return { items: [{ label: 'Image', value: 'Choose a photo above to compress it' },
          { label: 'Biggest saving', value: 'Smaller longest side, then JPEG or WebP quality 70-80' },
          { label: 'Screenshots and logos', value: 'PNG with fewer colours keeps text sharp' }] };
      }
      const notes = [];
      let suggestion = null;
      if (target) {
        suggestion = suggestForTarget(img.width, img.height, target);
        if (format !== 'image/png') {
          if (suggestion.maxSide && (!maxSide || maxSide > suggestion.maxSide)) maxSide = suggestion.maxSide;
          quality = Math.min(quality, suggestion.quality);
          notes.push(`For about ${L.fmt(target, 0)} KB the longest side is limited to ${suggestion.maxSide ? L.fmt(maxSide, 0) + ' pixels' : 'its own size'} and quality to ${quality}. If the Download button still shows more, lower the quality or the side a little.`);
        } else notes.push('A target size works best with JPEG or WebP; PNG sizes depend on how busy the picture is.');
      }
      const size = limitSide(img.width, img.height, maxSide);
      let out = size.width === img.width ? img : L.imageResize(img, size.width, size.height);
      if (format === 'image/png' && colours !== 'off') out = posterize(out, Number(colours));
      const clear = L.imageSeeThrough(img);
      if (format === 'image/jpeg' && clear) { out = L.imageFlatten(out, bg); notes.push(`JPEG has no transparency, so see-through parts become ${L.toHex(bg)}; choose PNG or WebP to keep them.`); }
      if (format === 'image/png' && colours === 'off') notes.push('PNG is lossless: it only gets smaller through a smaller size or fewer colours. For photos, JPEG or WebP is usually far smaller.');
      if (img.type === 'image/jpeg' && format === 'image/png') notes.push('A JPEG photo saved as PNG usually gets bigger, not smaller.');
      const name = (img.name || 'image').replace(/\.[A-Za-z0-9]{1,5}$/, '') + '-compressed';
      return {
        image: { width: out.width, height: out.height, data: out.data, format, quality: quality / 100, filename: name, caption: 'Compressed', originalBytes: img.size || 0 },
        items: [
          { label: 'Original', value: `${L.fmt(img.width, 0)} × ${L.fmt(img.height, 0)} pixels${img.size ? ', ' + L.fileSize(img.size) : ''}` },
          { label: 'New size in pixels', value: `${L.fmt(out.width, 0)} × ${L.fmt(out.height, 0)}${out.width === img.width ? ' (unchanged)' : ` (${L.fmt(out.width * out.height / (img.width * img.height) * 100, 0)}% of the pixels)`}` },
          { label: 'Saved as', value: format === 'image/png' ? 'PNG' + (colours !== 'off' ? `, ${colours} shades per channel` : '') : `${format === 'image/jpeg' ? 'JPEG' : 'WebP'}, quality ${quality}` },
          { label: 'New file size', value: 'shown on the Download button, with the saving' }
        ],
        note: notes.join(' ')
      };
    }
  };
  return { meta, spec, posterize, limitSide, suggestForTarget };
});
