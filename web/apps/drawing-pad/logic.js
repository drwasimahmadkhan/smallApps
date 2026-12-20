(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'drawing-pad', name: 'Drawing Pad', tagline: 'Simple sketching canvas',
    features: ['Sketch with a mouse, a finger or a stylus (works on phones and tablets)', '12 colours plus any colour you pick, six pen sizes and an eraser',
      'Undo stroke by stroke, and Clear (Undo brings it back)', 'Save as PNG on white, on a colour you choose, or with a transparent background',
      'Download at 1×, 2× or 3× size: the strokes are redrawn, so lines stay smooth', 'Nothing is uploaded or saved: the sketch lives only while this page is open']
  };

  const PALETTE = ['#000000', '#ffffff', '#808080', '#e53935', '#fb8c00', '#fdd835', '#43a047', '#00897b', '#1e88e5', '#8e24aa', '#ec407a', '#6d4c41'];
  const BACKGROUNDS = { white: 'White', transparent: 'Transparent', custom: 'The colour below' };
  const SCALES = { 1: '1× (same as the pad)', 2: '2× (sharper, for printing)', 3: '3×' };

  /**
   * The finished picture: the strokes redrawn at `scale` over the chosen background. At 1× the pad's own
   * pixels (painted by the same L.drawStrokes as the strokes go down) are reused when given, to save time.
   */
  function picture(drawing, scale, background, pixels) {
    if (scale === 1 && pixels && pixels.length === drawing.width * drawing.height * 4) {
      const img = { width: drawing.width, height: drawing.height, data: Uint8ClampedArray.from(pixels) };
      return background ? L.imageFlatten(img, background) : img;
    }
    return L.rasterStrokes(drawing.width * scale, drawing.height * scale, drawing.strokes, { scale, background });
  }

  const spec = {
    inputs: [
      { id: 'pad', label: 'Draw here', type: 'draw', width: 800, height: 560, background: '#ffffff', colors: PALETTE, customColor: true, sizes: [2, 4, 8, 16, 32, 64], size: 4, eraser: true,
        help: 'Pick a colour or the eraser, then draw. The eraser rubs back to the background.' },
      { id: 'background', label: 'Background of the PNG', type: 'select', value: 'white', options: Object.keys(BACKGROUNDS).map(k => ({ value: k, label: BACKGROUNDS[k] })) },
      { id: 'bgColor', label: 'Background colour', type: 'color', value: '#fff8e1', help: 'Used when the background is "The colour below".' },
      { id: 'scale', label: 'PNG size', type: 'select', value: '1', options: Object.keys(SCALES).map(k => ({ value: k, label: SCALES[k] })) }
    ],
    compute(v) {
      const bgKind = v.background === undefined || v.background === '' ? 'white' : v.background;
      L.choice(BACKGROUNDS, bgKind, 'background');
      const bg = bgKind === 'white' ? [255, 255, 255] : bgKind === 'custom' ? L.parseHexColor(v.bgColor, 'the background colour') : null;
      const sk = String(v.scale === undefined || v.scale === '' ? '1' : v.scale);
      L.choice(SCALES, sk, 'PNG size');
      const scale = Number(sk);
      const d = L.drawingInput(v.pad, 'the drawing');
      if (d && d.grid) L.fail('Could not read the drawing. Press Clear and draw again.');
      const bgText = bgKind === 'custom' ? L.toHex(bg) : BACKGROUNDS[bgKind];
      if (!d || !d.strokes.length) {
        return { items: [{ label: 'Picture', value: 'Draw on the pad above' }, { label: 'PNG size', value: SCALES[scale] }, { label: 'Background', value: bgText }],
          note: 'Nothing you draw is saved or uploaded. Download the PNG before closing the page.' };
      }
      const img = picture(d, scale, bg, v.pad && v.pad.data);
      const erasers = d.strokes.filter(s => s.erase).length;
      const colours = [...new Set(d.strokes.filter(s => !s.erase).map(s => s.color))];
      return {
        image: { width: img.width, height: img.height, data: img.data, format: 'image/png', filename: 'drawing', alt: 'Your drawing', caption: bgText + ' background' },
        items: [
          { label: 'PNG', value: `${L.fmt(img.width, 0)} × ${L.fmt(img.height, 0)} pixels` },
          { label: 'Strokes', value: L.fmt(d.strokes.length, 0) + (erasers ? ` (${erasers} with the eraser)` : '') },
          { label: 'Colours used', value: colours.length ? colours.join(', ') : 'none (only the eraser)' },
          { label: 'Background', value: bgText }
        ],
        note: 'Nothing you draw is saved or uploaded: download the PNG before closing the page. The eraser makes the paper show through, so it takes the background colour you choose here.'
      };
    }
  };
  return { meta, spec, picture, PALETTE };
});
