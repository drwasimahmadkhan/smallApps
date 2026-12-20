(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'profile-picture-cropper', name: 'Profile Picture Cropper', tagline: 'Round avatars from photos',
    features: ['Cuts a round profile picture from any photo, with smooth (anti-aliased) edges',
      'Zoom and move the circle onto the face with position numbers; see the result at once',
      'Optional coloured ring around the circle', 'Transparent corners (PNG) for websites and apps, or a coloured square behind the circle for apps that need a square',
      'Sizes from 128 to 2048 pixels; made in your browser, nothing uploaded']
  };

  const BACKS = { clear: 'Transparent corners (PNG)', colour: 'Coloured square behind the circle', square: 'Square photo, no circle' };

  /**
   * Draws the round avatar: each pixel is split into 4 × 4 sample points; points
   * inside the inner circle take the photo, points in the ring take the ring colour,
   * points outside take the background. Edge pixels mix them, which smooths the edge.
   */
  function roundMask(photo, ringPx, ring, back) {
    const n = photo.width, R = n / 2, inner = R - ringPx, out = new Uint8ClampedArray(n * n * 4), d = photo.data;
    const S = 4, total = S * S;
    for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
      const i = (y * n + x) * 4;
      const dc = Math.hypot(x + 0.5 - R, y + 0.5 - R);
      let nP = 0, nR = 0;
      if (dc <= inner - 0.71) nP = total;
      else if (dc > R + 0.71) nP = 0;
      else {
        for (let sy = 0; sy < S; sy++) for (let sx = 0; sx < S; sx++) {
          const r = Math.hypot(x + (sx + 0.5) / S - R, y + (sy + 0.5) / S - R);
          if (r <= inner) nP++; else if (r <= R) nR++;
        }
      }
      const nB = total - nP - nR;
      // Premultiplied mix of photo, ring and background by their share of the sample points.
      const pa = d[i + 3] * nP / total, ra = 255 * nR / total, ba = back[3] * nB / total;
      const a = pa + ra + ba;
      if (a <= 0) continue;
      for (let k = 0; k < 3; k++) out[i + k] = Math.round((d[i + k] * pa + ring[k] * ra + back[k] * ba) / a);
      out[i + 3] = Math.round(a);
    }
    return { width: n, height: n, data: out };
  }

  const spec = {
    inputs: [
      { id: 'img', label: 'Photo', type: 'image', help: 'Read in this browser; it is not uploaded.' },
      { id: 'size', label: 'Size (pixels, 128-2048)', type: 'number', value: '512', help: 'WhatsApp, Facebook and LinkedIn all accept 400-800.' },
      { id: 'zoom', label: 'Zoom (100 = whole width or height, 200 = twice as close)', type: 'number', value: '120' },
      { id: 'focusX', label: 'Left-right position of the circle (0-100, 50 = centre)', type: 'number', value: '50' },
      { id: 'focusY', label: 'Up-down position (0 = top, 100 = bottom)', type: 'number', value: '40', help: 'Faces are usually a little above the middle.' },
      { id: 'ring', label: 'Ring width (pixels, 0 for none)', type: 'number', value: '0' },
      { id: 'ringColour', label: 'Ring colour', type: 'color', value: '#3554d1' },
      { id: 'back', label: 'Outside the circle', type: 'select', value: 'clear', options: Object.keys(BACKS).map(k => ({ value: k, label: BACKS[k] })) },
      { id: 'backColour', label: 'Square colour', type: 'color', value: '#ffffff' }
    ],
    compute(v) {
      const img = L.imageInput(v.img, 'the photo');
      const n = L.num(v.size, 'size', { integer: true, min: 128, max: 2048 });
      const zoom = L.num(v.zoom, 'zoom', { min: 100, max: 1000 }) / 100;
      const fx = L.num(v.focusX, 'left-right position', { min: 0, max: 100 }) / 100;
      const fy = L.num(v.focusY, 'up-down position', { min: 0, max: 100 }) / 100;
      const ringPx = L.num(v.ring, 'ring width', { integer: true, min: 0, max: Math.floor(n / 4) });
      const ring = L.parseHexColor(v.ringColour, 'the ring colour');
      const backKind = L.choice(BACKS, v.back, 'background') && v.back;
      const backRgb = L.parseHexColor(v.backColour, 'the square colour');
      if (!img) {
        return { items: [{ label: 'Photo', value: 'Choose a photo above to make a round avatar' }, { label: 'Size', value: `${n} × ${n} pixels` },
          { label: 'Tip', value: 'A photo with the face in the upper middle works with the default position' }] };
      }
      const c = L.coverCrop(img.width, img.height, 1, 1, fx, fy, zoom);
      const photo = L.imageResize(L.imageCrop(img, c.x, c.y, c.width, c.height), n, n);
      const back = backKind === 'colour' ? backRgb.concat(255) : [0, 0, 0, 0];
      const out = backKind === 'square' ? L.imageFlatten(photo, backRgb) : roundMask(photo, ringPx, ring, back);
      const format = backKind === 'clear' ? 'image/png' : 'image/jpeg';
      const notes = [];
      if (c.width < n) notes.push(`The part of the photo used is only ${c.width} pixels wide, so it is enlarged to ${n} and may look soft. Zoom out or choose a smaller size.`);
      notes.push(backKind === 'clear' ? 'Saved as PNG so the corners stay see-through.' : 'Saved as JPEG (no transparency needed).');
      return {
        image: { width: n, height: n, data: out.data, format, quality: 0.92, filename: (img.name || 'photo').replace(/\.[A-Za-z0-9]{1,5}$/, '') + '-avatar', caption: BACKS[backKind] },
        items: [
          { label: 'Avatar', value: `${n} × ${n} pixels, ${format === 'image/png' ? 'PNG' : 'JPEG'}` },
          { label: 'Part of the photo used', value: `${L.fmt(c.width, 0)} × ${L.fmt(c.height, 0)} from left ${L.fmt(c.x, 0)}, top ${L.fmt(c.y, 0)}` },
          { label: 'Ring', value: ringPx && backKind !== 'square' ? `${ringPx} px, ${L.toHex(ring)}` : 'none' },
          { label: 'Original', value: `${L.fmt(img.width, 0)} × ${L.fmt(img.height, 0)} pixels` }
        ],
        note: notes.join(' ')
      };
    }
  };
  return { meta, spec, roundMask };
});
