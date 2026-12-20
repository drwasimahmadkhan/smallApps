(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'color-blindness-simulator', name: 'Color Blindness Simulator', tagline: 'Preview images for colour blindness',
    features: ['Shows how an image looks with protanopia (no red cones), deuteranopia (no green cones), tritanopia (no blue cones) and full colour blindness',
      'Uses the published matrices of Machado, Oliveira and Fernandes (2009) at full severity, applied in linear RGB',
      'All four side by side, or one at full size to download',
      'Checks two colours (say, a chart\'s red and green) and tells you which kinds of colour blindness make them hard to tell apart',
      'Runs in your browser; nothing is uploaded']
  };

  // Machado, G. M., Oliveira, M. M. and Fernandes, L. A. F. (2009), "A Physiologically-based Model for
  // Simulation of Color Vision Deficiency", IEEE TVCG 15(6). Matrices for severity 1.0 (dichromacy),
  // applied to linear RGB. Each row sums to 1, so greys stay grey. Achromatopsia is not in that paper:
  // it is shown as plain luminance (the Rec. 709 weights), the usual stand-in for seeing no colour.
  const TYPES = {
    protanopia: { label: 'Protanopia (red-blind)', m: [[0.152286, 1.052583, -0.204868], [0.114503, 0.786281, 0.099216], [-0.003882, -0.048116, 1.051998]] },
    deuteranopia: { label: 'Deuteranopia (green-blind)', m: [[0.367322, 0.860646, -0.227968], [0.280085, 0.672501, 0.047413], [-0.011820, 0.042940, 0.968881]] },
    tritanopia: { label: 'Tritanopia (blue-blind, rare)', m: [[1.255528, -0.076749, -0.178779], [-0.078411, 0.930809, 0.147602], [0.004733, 0.691367, 0.303900]] },
    achromatopsia: { label: 'Achromatopsia (no colour, very rare)', m: [[0.2126, 0.7152, 0.0722], [0.2126, 0.7152, 0.0722], [0.2126, 0.7152, 0.0722]] }
  };
  const VIEWS = Object.assign({ all: 'All four side by side' }, Object.keys(TYPES).reduce((o, k) => { o[k] = TYPES[k].label; return o; }, {}));

  const toLinear = v => { v /= 255; return v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
  const toSrgb = v => { const c = Math.max(0, Math.min(1, v)); return Math.round(255 * (c <= 0.0031308 ? 12.92 * c : 1.055 * Math.pow(c, 1 / 2.4) - 0.055)); };
  const LIN = new Float64Array(256).map((_, i) => toLinear(i));
  const BACK = new Uint8Array(65536).map((_, i) => toSrgb(i / 65535));

  /** One colour [r, g, b] as seen with the given type (exact formula). */
  function simulate(rgb, type) {
    const m = TYPES[type].m, l = rgb.map(toLinear);
    return m.map(row => toSrgb(row[0] * l[0] + row[1] * l[1] + row[2] * l[2]));
  }

  /** The whole image as seen with the given type (alpha kept). */
  function simulateImage(img, type) {
    const m = TYPES[type].m, d = img.data, out = new Uint8ClampedArray(d.length);
    for (let i = 0; i < d.length; i += 4) {
      const r = LIN[d[i]], g = LIN[d[i + 1]], b = LIN[d[i + 2]];
      for (let k = 0; k < 3; k++) {
        const v = m[k][0] * r + m[k][1] * g + m[k][2] * b;
        out[i + k] = BACK[Math.round(Math.max(0, Math.min(1, v)) * 65535)];
      }
      out[i + 3] = d[i + 3];
    }
    return { width: img.width, height: img.height, data: out };
  }

  /** CIE L*a*b* (D65) of an sRGB colour, for colour differences. */
  function lab(rgb) {
    const [r, g, b] = rgb.map(toLinear);
    const x = (0.4124564 * r + 0.3575761 * g + 0.1804375 * b) / 0.95047, y = 0.2126729 * r + 0.7151522 * g + 0.0721750 * b, z = (0.0193339 * r + 0.1191920 * g + 0.9503041 * b) / 1.08883;
    const f = t => (t > 216 / 24389 ? Math.cbrt(t) : (24389 / 27 * t + 16) / 116);
    return [116 * f(y) - 16, 500 * (f(x) - f(y)), 200 * (f(y) - f(z))];
  }
  /** CIE 1976 colour difference (ΔE*ab): about 2.3 is just noticeable side by side. */
  function deltaE(a, b) { const p = lab(a), q = lab(b); return Math.hypot(p[0] - q[0], p[1] - q[1], p[2] - q[2]); }
  function verdict(d) { return d < 10 ? 'hard to tell apart' : d < 25 ? 'different, but not strongly' : 'clearly different'; }

  const spec = {
    inputs: [
      { id: 'img', label: 'Image (optional)', type: 'image', help: 'A chart, map, poster or photo. Read in this browser only.' },
      { id: 'view', label: 'Show', type: 'select', value: 'all', options: Object.keys(VIEWS).map(k => ({ value: k, label: VIEWS[k] })) },
      { id: 'colour1', label: 'Colour pair check: first colour', type: 'color', value: '#d62728' },
      { id: 'colour2', label: 'Second colour', type: 'color', value: '#2ca02c', help: 'For example the red and green of a chart or a status light.' }
    ],
    compute(v) {
      const img = L.imageInput(v.img, 'the image');
      const view = L.choice(VIEWS, v.view, 'view') && v.view;
      const c1 = L.parseHexColor(v.colour1, 'the first colour'), c2 = L.parseHexColor(v.colour2, 'the second colour');
      if (L.toHex(c1) === L.toHex(c2)) L.fail('The two colours are the same. Pick the two colours you want to tell apart, such as the red and green of a chart.');
      const rows = [['Normal vision', L.toHex(c1), L.toHex(c2), L.fmt(deltaE(c1, c2), 1), verdict(deltaE(c1, c2))]];
      const hard = [];
      for (const t of Object.keys(TYPES)) {
        const a = simulate(c1, t), b = simulate(c2, t), d = deltaE(a, b);
        rows.push([TYPES[t].label, L.toHex(a), L.toHex(b), L.fmt(d, 1), verdict(d)]);
        if (d < 10) hard.push(TYPES[t].label.split(' (')[0]);
      }
      const result = {
        items: [
          { label: 'Colour pair', value: `${L.toHex(c1)} and ${L.toHex(c2)}` },
          { label: 'Hard to tell apart with', value: hard.length ? hard.join(', ') : 'none of the four types' },
          { label: 'How common', value: 'about 1 in 12 men and 1 in 200 women have a colour vision deficiency, mostly red-green (Colour Blind Awareness; lower in some populations)' }
        ],
        table: { caption: 'The two colours as each type sees them (difference is CIE ΔE 1976; under 10 is hard to tell apart side by side)', columns: ['Vision', 'Colour 1', 'Colour 2', 'Difference', 'Verdict'], rows },
        note: 'Simulation uses Machado, Oliveira and Fernandes (2009) at full severity (achromatopsia as plain luminance): people with milder (anomalous) colour vision see something in between. Screens and eyes differ, so treat it as a guide.' +
          (hard.length ? ' Tip: do not rely on colour alone; add labels, patterns or a lightness difference.' : '')
      };
      if (!img) return result;
      if (view === 'all') {
        // Each panel at most 800 pixels wide, in a 2 × 2 grid with a 4 pixel white gap.
        const s = Math.min(1, 800 / img.width, 800 / img.height);
        const w = Math.max(1, Math.round(img.width * s)), h = Math.max(1, Math.round(img.height * s));
        const small = s < 1 ? L.imageResize(img, w, h) : img;
        const grid = L.imageNew(w * 2 + 4, h * 2 + 4, [255, 255, 255, 255]);
        const labels = [];
        Object.keys(TYPES).forEach((t, i) => {
          const x = (i % 2) * (w + 4), y = Math.floor(i / 2) * (h + 4);
          L.imageDraw(grid, simulateImage(small, t), x, y);
          labels.push({ text: TYPES[t].label.split(' (')[0], x: x + 8, y: y + 8, size: Math.max(10, Math.round(Math.min(w, h) / 14)), color: '#ffffff', stroke: '#000000', bold: true, baseline: 'top' });
        });
        result.image = { width: grid.width, height: grid.height, data: grid.data, labels, format: 'image/png', filename: 'colour-blindness-all', caption: 'Protanopia, deuteranopia, tritanopia, achromatopsia' };
      } else {
        const out = simulateImage(img, view);
        result.image = { width: out.width, height: out.height, data: out.data, format: 'image/png', filename: (img.name || 'image').replace(/\.[A-Za-z0-9]{1,5}$/, '') + '-' + view, caption: TYPES[view].label };
      }
      return result;
    }
  };
  return { meta, spec, simulate, simulateImage, deltaE, lab, TYPES };
});
