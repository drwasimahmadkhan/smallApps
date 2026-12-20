(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'gradient-wallpaper-maker', name: 'Gradient Wallpaper Maker', tagline: 'Make gradient wallpapers for any screen',
    features: ['Wallpapers at the exact size of common phones, laptops and monitors (up to 4K), or any size you type',
      'Linear gradients at any angle, or radial from the centre, with two or three colours',
      'Gentle dithering removes the visible stripes (banding) smooth gradients often show',
      'Gives the matching CSS to use the same gradient on a web page', 'Saved as PNG in your browser; nothing is uploaded']
  };

  const SCREENS = {
    '1080x2400': 'Android phone 1080 × 2400', '1170x2532': 'iPhone 12-14 1170 × 2532', '1290x2796': 'iPhone 15/16 Pro Max 1290 × 2796',
    '1440x3200': 'Android phone QHD 1440 × 3200', '1366x768': 'Laptop 1366 × 768', '1920x1080': 'Full HD 1920 × 1080',
    '2560x1440': 'QHD monitor 2560 × 1440', '3840x2160': '4K monitor 3840 × 2160', '2048x2732': 'iPad Pro 12.9" 2048 × 2732', custom: 'Custom size (below)'
  };
  const KINDS = { linear: 'Linear (straight)', radial: 'Radial (from the centre)' };
  // 4 × 4 Bayer matrix: an ordered pattern of thresholds that spreads rounding evenly.
  const BAYER = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5];

  /**
   * Position 0-1 along the gradient for the centre of pixel x, y, following CSS:
   * a linear angle of 0° points up, 90° right; the gradient line is
   * |w sin a| + |h cos a| long so the corners get the end colours. Radial is a
   * circle reaching the farthest corner (CSS "circle farthest-corner").
   */
  function position(kind, w, h, angleDeg, x, y) {
    const px = x + 0.5 - w / 2, py = y + 0.5 - h / 2;
    if (kind === 'radial') return Math.hypot(px, py) / Math.hypot(w / 2, h / 2);
    const a = angleDeg * Math.PI / 180, sx = Math.sin(a), sy = -Math.cos(a);
    const len = Math.abs(w * sx) + Math.abs(h * sy);
    return (px * sx + py * sy) / len + 0.5;
  }

  /** Colour (unrounded) at t for evenly spaced stops, mixing in sRGB as CSS does by default. */
  function colourAt(stops, t) {
    const c = Math.max(0, Math.min(1, t)) * (stops.length - 1), i = Math.min(stops.length - 2, Math.floor(c)), f = c - i;
    return [0, 1, 2].map(k => stops[i][k] + (stops[i + 1][k] - stops[i][k]) * f);
  }

  function draw(w, h, kind, angle, stops, dither) {
    const out = L.imageNew(w, h, [0, 0, 0, 255]), d = out.data, n = stops.length - 1;
    // The same sums as position() and colourAt(), unrolled because a 4K wallpaper has 8 million pixels.
    const a = angle * Math.PI / 180, sx = Math.sin(a), sy = -Math.cos(a), len = Math.abs(w * sx) + Math.abs(h * sy), rad = Math.hypot(w / 2, h / 2);
    for (let y = 0; y < h; y++) {
      const py = y + 0.5 - h / 2;
      for (let x = 0; x < w; x++) {
        const px = x + 0.5 - w / 2;
        const t = kind === 'radial' ? Math.hypot(px, py) / rad : (px * sx + py * sy) / len + 0.5;
        const c = Math.max(0, Math.min(1, t)) * n, j = Math.min(n - 1, Math.floor(c)), f = c - j, s0 = stops[j], s1 = stops[j + 1];
        // With dither, a pixel rounds up when its fraction passes the pattern's threshold, so a value of
        // 100.5 becomes half 100s and half 101s instead of one flat band.
        const th = dither ? (BAYER[(y & 3) * 4 + (x & 3)] + 0.5) / 16 : 0.5, i = (y * w + x) * 4;
        d[i] = Math.floor(s0[0] + (s1[0] - s0[0]) * f + 1 - th);
        d[i + 1] = Math.floor(s0[1] + (s1[1] - s0[1]) * f + 1 - th);
        d[i + 2] = Math.floor(s0[2] + (s1[2] - s0[2]) * f + 1 - th);
      }
    }
    return out;
  }

  function css(kind, angle, hexes) {
    return kind === 'radial' ? `background: radial-gradient(circle farthest-corner, ${hexes.join(', ')});` : `background: linear-gradient(${L.fmtSmart(angle, 2)}deg, ${hexes.join(', ')});`;
  }

  const spec = {
    inputs: [
      { id: 'screen', label: 'Screen', type: 'select', value: '1080x2400', options: Object.keys(SCREENS).map(k => ({ value: k, label: SCREENS[k] })) },
      { id: 'width', label: 'Custom width (pixels)', type: 'number', value: '1080' },
      { id: 'height', label: 'Custom height (pixels)', type: 'number', value: '1920' },
      { id: 'kind', label: 'Gradient', type: 'select', value: 'linear', options: Object.keys(KINDS).map(k => ({ value: k, label: KINDS[k] })) },
      { id: 'angle', label: 'Angle in degrees (linear: 0 = upwards, 90 = to the right, 135 = to the bottom right)', type: 'number', value: '160' },
      { id: 'c1', label: 'Start colour', type: 'color', value: '#0f2027' },
      { id: 'c2', label: 'Middle colour', type: 'color', value: '#2c5364' },
      { id: 'useC3', label: 'Use a third colour', type: 'checkbox', value: true },
      { id: 'c3', label: 'End colour', type: 'color', value: '#00b4db' },
      { id: 'dither', label: 'Smooth out banding (dither)', type: 'checkbox', value: true }
    ],
    compute(v) {
      const screen = L.choice(SCREENS, v.screen, 'screen') && v.screen;
      let w, h;
      if (screen === 'custom') {
        w = L.num(v.width, 'width', { integer: true, min: 16, max: 7680 });
        h = L.num(v.height, 'height', { integer: true, min: 16, max: 7680 });
        if (w * h > L.MAX_IMAGE_PIXELS) L.fail(`${w} × ${h} is ${L.fmt(w * h / 1e6, 1)} megapixels; the limit is ${L.MAX_IMAGE_PIXELS / 1e6}.`);
      } else [w, h] = screen.split('x').map(Number);
      const kind = L.choice(KINDS, v.kind, 'gradient type') && v.kind;
      const angle = L.num(v.angle, 'angle', { min: -360, max: 360 });
      const stops = [L.parseHexColor(v.c1, 'the start colour'), L.parseHexColor(v.c2, 'the middle colour')];
      if (v.useC3) stops.push(L.parseHexColor(v.c3, 'the end colour'));
      const hexes = stops.map(L.toHex);
      const img = draw(w, h, kind, angle, stops, !!v.dither);
      const same = hexes.every(x => x === hexes[0]);
      return {
        image: { width: w, height: h, data: img.data, format: 'image/png', filename: `gradient-wallpaper-${w}x${h}`, caption: screen === 'custom' ? 'Custom' : SCREENS[screen] },
        items: [
          { label: 'Size', value: `${L.fmt(w, 0)} × ${L.fmt(h, 0)} pixels (${w > h ? 'landscape' : w < h ? 'portrait' : 'square'})` },
          { label: 'Gradient', value: kind === 'radial' ? 'radial, from the centre out' : `linear at ${L.fmtSmart(angle, 2)}°` },
          { label: 'Colours', value: hexes.join(' → ') },
          { label: 'Dither', value: v.dither ? 'on (no visible stripes)' : 'off' }
        ],
        text: css(kind, angle, hexes),
        note: (same ? 'All colours are the same, so the wallpaper is one flat colour. ' : '') + 'The CSS line gives the same gradient on a web page. Set it as your wallpaper from the downloaded PNG.'
      };
    }
  };
  return { meta, spec, position, colourAt, draw, css };
});
