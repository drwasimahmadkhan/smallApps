(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'thumbnail-maker', name: 'Thumbnail Maker', tagline: 'YouTube thumbnail layouts',
    features: ['Makes a 1280 × 720 thumbnail, the size YouTube recommends, from your photo and a title',
      'Four layouts: title band at the bottom, photo with a side panel, big title over a darkened photo, or a plain colour card',
      'Bold, outlined title text sized to its length and wrapped to fit; an optional badge such as "EP 5" or "NEW"',
      'Keeps text out of the bottom-right corner, where YouTube shows the video length', 'Title in any language, Urdu included; saved as JPEG in your browser']
  };

  const W = 1280, H = 720;
  const LAYOUTS = {
    band: 'Photo with a title band at the bottom', split: 'Photo on the left, title panel on the right',
    overlay: 'Big title over a darkened photo', plain: 'Plain colour card (no photo needed)'
  };

  /** Where the photo goes and where the title sits (in thumbnail pixels) for a layout. */
  function layout(name) {
    switch (name) {
      case 'band': return { photo: { x: 0, y: 0, w: W, h: H }, panel: { x: 0, y: 490, w: W, h: 230, alpha: 230 }, title: { x: 48, y: 605, align: 'left', maxWidth: 1000 } };
      case 'split': return { photo: { x: 0, y: 0, w: 704, h: H }, panel: { x: 704, y: 0, w: 576, h: H, alpha: 255 }, title: { x: 744, y: 360, align: 'left', maxWidth: 496 } };
      case 'overlay': return { photo: { x: 0, y: 0, w: W, h: H }, panel: null, title: { x: 640, y: 360, align: 'center', maxWidth: 1100 } };
      default: return { photo: null, panel: null, title: { x: 640, y: 360, align: 'center', maxWidth: 1100 } };
    }
  }

  /** Title size in pixels: shorter titles get bigger letters; the narrow side panel gets three quarters. */
  function titleSize(text, name) {
    const n = Array.from(text).length;
    const size = n <= 18 ? 120 : n <= 36 ? 96 : 76;
    return name === 'split' ? Math.round(size * 0.75) : size;
  }

  const spec = {
    inputs: [
      { id: 'img', label: 'Photo (optional for the plain card)', type: 'image', help: 'A clear face or object works best. Read in this browser only.' },
      { id: 'layout', label: 'Layout', type: 'select', value: 'band', options: Object.keys(LAYOUTS).map(k => ({ value: k, label: LAYOUTS[k] })) },
      { id: 'title', label: 'Title (keep it short: 2-6 words)', type: 'text', value: 'Easy Biryani in 30 Minutes' },
      { id: 'badge', label: 'Badge (optional, like EP 5 or NEW)', type: 'text', value: 'NEW' },
      { id: 'accent', label: 'Band, panel and badge colour', type: 'color', value: '#d62828' },
      { id: 'textColour', label: 'Title colour', type: 'color', value: '#ffffff' },
      { id: 'background', label: 'Background colour (plain card, or with no photo)', type: 'color', value: '#1d3557' },
      { id: 'darken', label: 'Darken the photo (%, 0-80)', type: 'number', value: '35', help: 'Helps the title stand out in the "big title" layout.' }
    ],
    compute(v) {
      const img = L.imageInput(v.img, 'the photo');
      const name = L.choice(LAYOUTS, v.layout, 'layout') && v.layout;
      const title = String(v.title || '').trim();
      const badge = String(v.badge || '').trim();
      if (!title) L.fail('Type a title for the thumbnail.');
      if (Array.from(title).length > 60) L.fail('Keep the title to 60 characters or fewer: thumbnails are seen small, on phones.');
      if (Array.from(badge).length > 12) L.fail('Keep the badge to 12 characters or fewer.');
      const accent = L.parseHexColor(v.accent, 'the accent colour');
      const fg = L.toHex(L.parseHexColor(v.textColour, 'the title colour'));
      const bg = L.parseHexColor(v.background, 'the background colour');
      const darken = L.num(v.darken, 'darkening', { min: 0, max: 80 });
      const lay = layout(name);
      const out = L.imageNew(W, H, bg.concat(255));
      const notes = [];
      if (lay.photo && img) {
        const p = lay.photo;
        const c = L.coverCrop(img.width, img.height, p.w, p.h, 0.5, 0.4); // a little above centre keeps heads in
        L.imageDraw(out, L.imageResize(L.imageCrop(img, c.x, c.y, c.width, c.height), p.w, p.h), p.x, p.y);
        if (name === 'overlay' && darken) L.imageFillRect(out, 0, 0, W, H, [0, 0, 0, Math.round(darken / 100 * 255)]);
        if (c.width < p.w * 0.6) notes.push(`The photo is small (${img.width} × ${img.height}), so it is enlarged and may look soft. Use one at least 1280 pixels wide.`);
      } else if (lay.photo) notes.push('No photo chosen: the photo area shows the background colour.');
      if (lay.panel) L.imageFillRect(out, lay.panel.x, lay.panel.y, lay.panel.w, lay.panel.h, accent.concat(lay.panel.alpha));
      const size = titleSize(title, name);
      const labels = [{ text: title, x: lay.title.x, y: lay.title.y, size, bold: true, color: fg, align: lay.title.align,
        baseline: 'middle', maxWidth: lay.title.maxWidth, maxLines: name === 'band' ? 2 : 3, lineHeight: Math.round(size * 1.08), stroke: '#000000', shadow: true }];
      if (badge) {
        // Top-left badge: width estimated at 0.62 of the letter size per character plus padding.
        const bs = 56, bw = Math.min(520, Math.round(Array.from(badge).length * bs * 0.62 + 48));
        L.imageFillRect(out, 40, 40, bw, 84, accent.concat(255));
        labels.push({ text: badge, x: 40 + bw / 2, y: 82, size: bs, bold: true, color: fg, align: 'center', baseline: 'middle' });
      }
      return {
        image: { width: W, height: H, data: out.data, format: 'image/jpeg', quality: 0.9, filename: 'thumbnail-' + name, caption: LAYOUTS[name], labels },
        items: [
          { label: 'Thumbnail', value: '1280 × 720 pixels (16:9), JPEG' },
          { label: 'Layout', value: LAYOUTS[name] },
          { label: 'Title size', value: `${size} px, up to ${labels[0].maxLines} lines` },
          { label: 'YouTube limit', value: 'under 2 MB (the size shows on the Download button)' }
        ],
        note: notes.concat(['Text stays clear of the bottom-right corner, where YouTube shows the video length. A very long word may still run past the edge: check the preview.']).join(' ')
      };
    }
  };
  return { meta, spec, layout, titleSize, W, H };
});
