(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'image-format-converter', name: 'Image Format Converter', tagline: 'Convert between PNG, JPEG and WebP',
    features: ['Converts PNG, JPEG, WebP, GIF and BMP images to PNG, JPEG or WebP',
      'Tells you what changes: JPEG loses transparency and a little detail, PNG keeps every pixel, WebP does both well',
      'Finds see-through pixels and lets you choose the background colour they get in a JPEG',
      'Quality setting for JPEG and WebP; if your browser cannot save WebP it says so and gives a PNG',
      'Keeps the same width and height; nothing is uploaded']
  };

  const TARGETS = { 'image/png': 'PNG', 'image/jpeg': 'JPEG', 'image/webp': 'WebP' };
  const KNOWN = { 'image/png': 'PNG', 'image/jpeg': 'JPEG', 'image/webp': 'WebP', 'image/gif': 'GIF', 'image/bmp': 'BMP', 'image/svg+xml': 'SVG', 'image/avif': 'AVIF', 'image/x-icon': 'ICO' };
  const BY_EXT = { png: 'image/png', jpg: 'image/jpeg', jpeg: 'image/jpeg', jfif: 'image/jpeg', webp: 'image/webp', gif: 'image/gif', bmp: 'image/bmp', svg: 'image/svg+xml', avif: 'image/avif', ico: 'image/x-icon' };

  /** The source type: the browser's MIME type, else the file extension, else unknown. */
  function sourceType(img) {
    if (img.type && L.hasOwn(KNOWN, img.type)) return img.type;
    const m = /\.([A-Za-z0-9]+)$/.exec(img.name || '');
    return m && L.hasOwn(BY_EXT, m[1].toLowerCase()) ? BY_EXT[m[1].toLowerCase()] : '';
  }

  /** Plain-language notes on what the conversion from → to keeps and loses. */
  function advice(from, to, seeThrough, total) {
    const notes = [];
    if (from === to) notes.push(`It is already ${TARGETS[to]}: converting again ${to === 'image/png' ? 'only re-packs it' : 'loses a little more detail each time'}.`);
    if (to === 'image/jpeg') {
      notes.push('JPEG is best for photos and is read everywhere, but it blurs sharp text a little.');
      if (seeThrough) notes.push(`${L.fmt(seeThrough / total * 100, seeThrough / total < 0.01 ? 2 : 0)}% of the pixels are see-through; JPEG has no transparency, so they get the background colour.`);
    }
    if (to === 'image/png') {
      notes.push('PNG keeps every pixel exactly and keeps transparency; it is best for screenshots, logos and text.');
      if (from === 'image/jpeg' || from === 'image/webp') notes.push('A photo saved as PNG is usually several times bigger than the JPEG.');
    }
    if (to === 'image/webp') notes.push('WebP files are typically 25-34% smaller than JPEG at the same look (Google’s own measurements) and keep transparency. Very old apps and Windows Photo Viewer may not open it.');
    if (from === 'image/gif') notes.push('Only the first frame of an animated GIF is converted.');
    if (from === 'image/svg+xml') notes.push('The SVG is turned into pixels at its own size, so it will no longer scale without blurring.');
    return notes;
  }

  const spec = {
    inputs: [
      { id: 'img', label: 'Image', type: 'image', help: 'PNG, JPEG, WebP, GIF, BMP (or SVG with a set size). Read in this browser only.' },
      { id: 'to', label: 'Convert to', type: 'select', value: 'image/jpeg', options: Object.keys(TARGETS).map(k => ({ value: k, label: TARGETS[k] })) },
      { id: 'quality', label: 'Quality for JPEG and WebP (1-100)', type: 'number', value: '92', help: '92 looks like the original; lower is smaller.' },
      { id: 'background', label: 'Background for see-through parts (JPEG)', type: 'color', value: '#ffffff' }
    ],
    compute(v) {
      const img = L.imageInput(v.img, 'the image');
      const to = L.choice(TARGETS, v.to, 'format to convert to') && v.to;
      const q = L.num(v.quality, 'quality', { integer: true, min: 1, max: 100 });
      const bg = L.parseHexColor(v.background, 'the background colour');
      if (!img) {
        return { items: [{ label: 'Image', value: 'Choose an image above to convert it' }, { label: 'Converting to', value: TARGETS[to] },
          { label: 'Reads', value: 'PNG, JPEG, WebP, GIF, BMP' }], note: advice('', to, 0, 1).join(' ') };
      }
      const from = sourceType(img);
      const total = img.width * img.height;
      const clear = L.imageSeeThrough(img);
      const out = to === 'image/jpeg' && clear ? L.imageFlatten(img, bg) : img;
      const stem = (img.name || 'image').replace(/\.[A-Za-z0-9]{1,5}$/, '');
      return {
        image: { width: out.width, height: out.height, data: out.data, format: to, quality: q / 100, filename: stem, caption: TARGETS[to], originalBytes: img.size || 0 },
        items: [
          { label: 'Conversion', value: `${KNOWN[from] || 'Image'} → ${TARGETS[to]}` },
          { label: 'Size', value: `${L.fmt(img.width, 0)} × ${L.fmt(img.height, 0)} pixels (unchanged)` },
          { label: 'See-through pixels', value: clear ? `${L.fmt(clear, 0)} of ${L.fmt(total, 0)}` + (to === 'image/jpeg' ? ` → filled with ${L.toHex(bg)}` : ' (kept)') : 'none' },
          { label: 'Quality', value: to === 'image/png' ? 'lossless (quality not used)' : String(q) },
          { label: 'Original file', value: img.size ? L.fileSize(img.size) : 'size unknown' }
        ],
        note: advice(from, to, clear, total).join(' ')
      };
    }
  };
  return { meta, spec, sourceType, advice };
});
