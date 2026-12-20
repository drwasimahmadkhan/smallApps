(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'color-picker-from-image', name: 'Color Picker from Image', tagline: 'Pick colours from an uploaded image',
    features: ['Reads the exact colour at any point of a photo, logo or screenshot as HEX, RGB and HSL',
      'Averages a small square around the point (3 × 3 up to 9 × 9) to ignore noise in photos',
      'Finds the main colours of the whole image (2 to 12) with how much of it each covers',
      'Shows where the point is on a preview, and a palette strip to download', 'Everything stays in your browser']
  };

  const SAMPLES = { '1': 'Just that pixel', '3': '3 × 3 average', '5': '5 × 5 average', '9': '9 × 9 average' };

  /** HSL of [r, g, b] as [hue 0-360, saturation %, lightness %], rounded. */
  function hsl(rgb) {
    const r = rgb[0] / 255, g = rgb[1] / 255, b = rgb[2] / 255;
    const max = Math.max(r, g, b), min = Math.min(r, g, b), l = (max + min) / 2, d = max - min;
    if (d === 0) return [0, 0, Math.round(l * 100)];
    const s = d / (1 - Math.abs(2 * l - 1));
    let h = max === r ? ((g - b) / d) % 6 : max === g ? (b - r) / d + 2 : (r - g) / d + 4;
    h = Math.round(h * 60); if (h < 0) h += 360;
    return [h % 360, Math.round(s * 100), Math.round(l * 100)];
  }

  /** Average colour of the size × size square centred on x, y (clipped at the edges; see-through pixels count by their alpha). */
  function average(img, x, y, size) {
    const half = Math.floor(size / 2);
    let r = 0, g = 0, b = 0, a = 0, n = 0;
    for (let yy = Math.max(0, y - half); yy <= Math.min(img.height - 1, y + half); yy++) {
      for (let xx = Math.max(0, x - half); xx <= Math.min(img.width - 1, x + half); xx++) {
        const i = (yy * img.width + xx) * 4, al = img.data[i + 3];
        r += img.data[i] * al; g += img.data[i + 1] * al; b += img.data[i + 2] * al; a += al; n++;
      }
    }
    return a ? [Math.round(r / a), Math.round(g / a), Math.round(b / a), Math.round(a / n)] : [0, 0, 0, 0];
  }

  /**
   * Main colours: pixels that are mostly opaque are sampled (at most about 200,000, evenly
   * spread); when there are no more distinct colours than asked for they are returned
   * exactly, otherwise median cut gives starting groups that a few k-means rounds refine.
   * Returns [{ rgb, count, share }] biggest first.
   */
  function mainColours(img, k) {
    const total = img.width * img.height, step = Math.max(1, Math.ceil(total / 200000));
    const px = [];
    for (let p = 0; p < total; p += step) { const i = p * 4; if (img.data[i + 3] >= 128) px.push([img.data[i], img.data[i + 1], img.data[i + 2]]); }
    if (!px.length) return [];
    const exact = new Map();
    for (const c of px) { const key = (c[0] << 16) | (c[1] << 8) | c[2]; exact.set(key, (exact.get(key) || 0) + 1); if (exact.size > k) break; }
    let groups;
    if (exact.size <= k) {
      groups = [...exact.entries()].map(([key, count]) => ({ rgb: [key >> 16, (key >> 8) & 255, key & 255], count }));
    } else {
      // Median cut: keep splitting the group with the widest channel at its median.
      let boxes = [px];
      while (boxes.length < k) {
        let best = -1, bestRange = 0, bestCh = 0;
        boxes.forEach((bx, bi) => {
          if (bx.length < 2) return;
          for (let ch = 0; ch < 3; ch++) {
            let lo = 255, hi = 0; for (const c of bx) { if (c[ch] < lo) lo = c[ch]; if (c[ch] > hi) hi = c[ch]; }
            if (hi - lo > bestRange) { bestRange = hi - lo; best = bi; bestCh = ch; }
          }
        });
        if (best < 0) break;
        const bx = boxes[best].slice().sort((a, b) => a[bestCh] - b[bestCh]), mid = bx.length >> 1;
        boxes.splice(best, 1, bx.slice(0, mid), bx.slice(mid));
      }
      let centres = boxes.map(bx => [0, 1, 2].map(ch => bx.reduce((s, c) => s + c[ch], 0) / bx.length));
      let counts = [];
      for (let round = 0; round < 6; round++) {
        const sums = centres.map(() => [0, 0, 0]); counts = centres.map(() => 0);
        for (const c of px) {
          let bi = 0, bd = Infinity;
          for (let j = 0; j < centres.length; j++) { const e = centres[j], d = (c[0] - e[0]) ** 2 + (c[1] - e[1]) ** 2 + (c[2] - e[2]) ** 2; if (d < bd) { bd = d; bi = j; } }
          sums[bi][0] += c[0]; sums[bi][1] += c[1]; sums[bi][2] += c[2]; counts[bi]++;
        }
        centres = centres.map((e, j) => (counts[j] ? sums[j].map(s => s / counts[j]) : e));
      }
      groups = centres.map((e, j) => ({ rgb: e.map(Math.round), count: counts[j] })).filter(g => g.count > 0);
    }
    return groups.sort((a, b) => b.count - a.count).map(g => ({ rgb: g.rgb, count: g.count, share: g.count / px.length }));
  }

  /** A copy (at most 640 px wide) with a black-and-white crosshair at the picked point. */
  function markedPreview(img, x, y) {
    const s = Math.min(1, 640 / img.width, 640 / img.height);
    const w = Math.max(1, Math.round(img.width * s)), h = Math.max(1, Math.round(img.height * s));
    const out = s < 1 ? L.imageResize(img, w, h) : { width: img.width, height: img.height, data: img.data.slice() };
    const cx = Math.min(w - 1, Math.floor((x + 0.5) * s)), cy = Math.min(h - 1, Math.floor((y + 0.5) * s));
    for (let d = 3; d <= 12; d++) {
      for (const [dx, dy] of [[d, 0], [-d, 0], [0, d], [0, -d]]) {
        for (const off of [-1, 1]) L.imageFillRect(out, cx + dx + (dy ? off : 0), cy + dy + (dx ? off : 0), 1, 1, [0, 0, 0, 255]);
        L.imageFillRect(out, cx + dx, cy + dy, 1, 1, [255, 255, 255, 255]);
      }
    }
    return out;
  }

  const spec = {
    inputs: [
      { id: 'img', label: 'Image', type: 'image', help: 'A photo, logo or screenshot. Read in this browser only.' },
      { id: 'x', label: 'Point: pixels from the left', type: 'number', value: '0', help: 'The image size is shown below once chosen.' },
      { id: 'y', label: 'Point: pixels from the top', type: 'number', value: '0' },
      { id: 'sample', label: 'Read', type: 'select', value: '1', options: Object.keys(SAMPLES).map(k => ({ value: k, label: SAMPLES[k] })) },
      { id: 'count', label: 'Main colours to find (2-12)', type: 'number', value: '6' }
    ],
    compute(v) {
      const img = L.imageInput(v.img, 'the image');
      const x = L.num(v.x, 'the left position', { integer: true, min: 0 });
      const y = L.num(v.y, 'the top position', { integer: true, min: 0 });
      const size = Number(L.choice(SAMPLES, String(v.sample), 'sample size') && v.sample);
      const k = L.num(v.count, 'number of main colours', { integer: true, min: 2, max: 12 });
      if (!img) {
        return { items: [{ label: 'Image', value: 'Choose an image above to read its colours' }, { label: 'Point', value: `${x}, ${y} (0, 0 is the top-left corner)` },
          { label: 'Main colours', value: `the ${k} most used will be listed` }] };
      }
      if (x >= img.width || y >= img.height) L.fail(`The point ${x}, ${y} is outside the image, which is ${img.width} × ${img.height} pixels. Use 0 to ${img.width - 1} from the left and 0 to ${img.height - 1} from the top.`);
      const c = average(img, x, y, size);
      const hex = L.toHex(c), h = hsl(c);
      const palette = mainColours(img, k);
      const strip = L.imageNew(Math.max(1, palette.length) * 80, 80, [255, 255, 255, 255]);
      palette.forEach((p, i) => L.imageFillRect(strip, i * 80, 0, 80, 80, p.rgb.concat(255)));
      const items = [
        { label: `Colour at ${x}, ${y}`, value: hex },
        { label: 'RGB', value: `rgb(${c[0]}, ${c[1]}, ${c[2]})` },
        { label: 'HSL', value: `hsl(${h[0]}, ${h[1]}%, ${h[2]}%)` },
        { label: 'Image size', value: `${L.fmt(img.width, 0)} × ${L.fmt(img.height, 0)} pixels` }
      ];
      if (c[3] < 255) items.push({ label: 'Opacity', value: c[3] === 0 ? 'fully see-through here (no colour)' : `${L.fmt(c[3] / 255 * 100, 0)}%` });
      return {
        swatch: hex,
        images: [
          Object.assign(markedPreview(img, x, y), { format: 'image/png', filename: 'picked-point', caption: 'Where the colour is read' }),
          Object.assign(strip, { format: 'image/png', filename: 'palette', caption: 'Main colours' })
        ],
        items,
        table: { caption: 'Main colours of the whole image', columns: ['HEX', 'RGB', 'Share of the image'], rows: palette.map(p => [L.toHex(p.rgb), p.rgb.join(', '), L.fmt(p.share * 100, 1) + '%']) },
        note: palette.length ? '' : 'The image is see-through everywhere, so it has no main colours.'
      };
    }
  };
  return { meta, spec, hsl, average, mainColours };
});
