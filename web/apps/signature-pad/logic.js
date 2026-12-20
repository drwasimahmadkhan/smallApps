(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'signature-pad', name: 'Signature Pad', tagline: 'Draw a signature and save PNG',
    features: ['Sign with a mouse, a finger on a phone, or a stylus; Undo and Clear', 'Black or blue ink and four pen sizes',
      'Trims the empty space around your signature and adds a margin you choose', 'PNG with a transparent or white background, at the width you choose (sharp, redrawn at that size)',
      'SVG download built from your pen strokes, for printing at any size', 'Never saved or uploaded: the pad is empty again when you close the page']
  };

  const MAX_HEIGHT = 4000;
  const BACKGROUNDS = { transparent: 'Transparent (to place over a document)', white: 'White' };

  /** A number with at most 2 decimals and no trailing zeros, for SVG coordinates. */
  function n2(x) { const r = Math.round(x * 100) / 100; return String(Object.is(r, -0) ? 0 : r); }

  /** SVG of the strokes, drawn with the fit from L.fitStrokes: one path per stroke, round caps and joins. */
  function toSVG(strokes, fit, background) {
    const paths = strokes.map(st => {
      const p = st.points.map(q => [n2(q[0] * fit.scale + fit.dx), n2(q[1] * fit.scale + fit.dy)]);
      const d = 'M' + p[0][0] + ' ' + p[0][1] + 'L' + (p.length > 1 ? p.slice(1) : p).map(q => q[0] + ' ' + q[1]).join(' ');
      return `<path d="${d}" stroke="${st.color}" stroke-width="${n2(st.size * fit.scale)}"/>`;
    });
    const bg = background === 'white' ? `<rect width="${fit.width}" height="${fit.height}" fill="#ffffff"/>` : '';
    return `<svg xmlns="http://www.w3.org/2000/svg" width="${fit.width}" height="${fit.height}" viewBox="0 0 ${fit.width} ${fit.height}">${bg}` +
      `<g fill="none" stroke-linecap="round" stroke-linejoin="round">${paths.join('')}</g></svg>`;
  }

  /** Everything the app makes from a signature: the fit, the PNG pixels and the SVG text. */
  function render(sig, width, margin, background) {
    const b = L.strokeBounds(sig.strokes);
    const fit = L.fitStrokes(b, width, margin);
    if (fit.height > MAX_HEIGHT) {
      const most = Math.max(2 * margin + 1, Math.floor((MAX_HEIGHT - 2 * margin) * b.width / b.height + 2 * margin));
      L.fail(`This signature is tall and narrow: ${L.fmt(width, 0)} pixels wide it would be ${L.fmt(fit.height, 0)} pixels tall. Choose a PNG width of at most ${L.fmt(most, 0)}, or sign wider.`);
    }
    const img = L.rasterStrokes(fit.width, fit.height, sig.strokes, { scale: fit.scale, dx: fit.dx, dy: fit.dy, background: background === 'white' ? [255, 255, 255] : null });
    return { bounds: b, fit, img, svg: toSVG(sig.strokes, fit, background) };
  }

  const NOTE = 'A drawn signature is only a picture of your signature. Anyone who gets the file can copy it, and it is not a certified digital signature: it does not prove who signed or that a document was not changed afterwards. Use it only where a scanned or drawn signature is accepted. Nothing is saved: the pad is empty again when you close this page.';

  const spec = {
    inputs: [
      { id: 'pad', label: 'Sign here', type: 'draw', width: 600, height: 220, background: '#ffffff', colors: ['#000000', '#1f3a93'], sizes: [2, 3, 4, 6], size: 3,
        help: 'Use a mouse, your finger or a stylus. On a phone, turning it sideways gives more room.' },
      { id: 'background', label: 'Background', type: 'select', value: 'transparent', options: Object.keys(BACKGROUNDS).map(k => ({ value: k, label: BACKGROUNDS[k] })) },
      { id: 'width', label: 'PNG width (pixels)', type: 'number', value: '600', help: '600 suits most forms; 1200 for print. The height follows the shape of your signature.' },
      { id: 'margin', label: 'Margin around the ink (pixels)', type: 'number', value: '16' }
    ],
    compute(v) {
      const width = L.num(v.width, 'the PNG width', { integer: true, min: 50, max: 4000 });
      const margin = L.num(v.margin, 'the margin', { integer: true, min: 0, max: 500 });
      const background = v.background === undefined || v.background === '' ? 'transparent' : v.background;
      L.choice(BACKGROUNDS, background, 'background');
      const sig = L.drawingInput(v.pad, 'the signature');
      if (sig && sig.grid) L.fail('Could not read the signature. Press Clear and sign again.');
      if (sig && sig.strokes.some(st => st.erase)) L.fail('The signature pad has no eraser: use Undo to take back a stroke.');
      if (!sig || !sig.strokes.length) {
        return { items: [{ label: 'Signature', value: 'Sign in the box above' }, { label: 'PNG width', value: L.fmt(width, 0) + ' pixels' }, { label: 'Background', value: BACKGROUNDS[background] }], note: NOTE };
      }
      if (width <= 2 * margin) L.fail(`The PNG width must be more than twice the margin (${L.fmt(2 * margin, 0)} pixels).`);
      const r = render(sig, width, margin, background);
      const dots = sig.strokes.length;
      return {
        image: { width: r.img.width, height: r.img.height, data: r.img.data, format: 'image/png', filename: 'signature', alt: 'Your signature', caption: BACKGROUNDS[background] + ' background' },
        svg: r.svg, svgFilename: 'signature.svg', svgAlt: 'Your signature as SVG',
        items: [
          { label: 'Signature PNG', value: `${L.fmt(r.fit.width, 0)} × ${L.fmt(r.fit.height, 0)} pixels` },
          { label: 'Ink on the pad', value: `${L.fmt(r.bounds.width, 0)} × ${L.fmt(r.bounds.height, 0)} pixels, ${dots} ${dots === 1 ? 'stroke' : 'strokes'}` },
          { label: 'Enlarged', value: `${L.fmtSmart(r.fit.scale, 2)}× (pen lines grow with it)` },
          { label: 'Background', value: BACKGROUNDS[background] }
        ],
        note: (r.fit.scale > 4 ? 'Your signature is small on the pad, so it is enlarged a lot: sign bigger for smoother curves. ' : '') + NOTE
      };
    }
  };
  return { meta, spec, toSVG, render };
});
