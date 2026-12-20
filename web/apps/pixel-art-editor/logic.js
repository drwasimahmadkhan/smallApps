(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'pixel-art-editor', name: 'Pixel Art Editor', tagline: 'Make pixel art and export PNG',
    features: ['Grids from 8 × 8 to 64 × 64: tap a square to colour it, drag to paint a line of squares', '16-colour palette plus any colour you pick, an eraser and a flood fill',
      'Undo step by step; changing the grid size keeps your drawing in the top-left corner', 'PNG export at 1 to 64 pixels per square with nearest-neighbour scaling, so edges stay crisp',
      'Transparent, white or coloured background', 'A text copy of the grid (one letter per colour, with a legend) and a colour count table',
      'Nothing is uploaded or saved: export before closing the page']
  };

  const PALETTE = ['#000000', '#ffffff', '#9e9e9e', '#424242', '#d32f2f', '#ff8a65', '#ffa000', '#ffeb3b', '#7cb342', '#2e7d32', '#00acc1', '#1565c0', '#7e57c2', '#f06292', '#8d6e63', '#ffe0bd'];
  const BACKGROUNDS = { transparent: 'Transparent', white: 'White', custom: 'The colour below' };
  const SYMBOLS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789';
  const MAX_SIDE = 4096;

  /** Colours in the order they first appear (left to right, top to bottom) with how many squares use each. */
  function colourCounts(cells) {
    const m = new Map();
    for (const c of cells) if (c) m.set(c, (m.get(c) || 0) + 1);
    return [...m.entries()].map(([color, count]) => ({ color, count }));
  }

  /**
   * The grid as text: a legend ('.' = empty, A = first colour, ...) then one line per row.
   * With more colours than letters and digits (62), each row is the squares' hex codes instead, separated by commas.
   */
  function gridText(art) {
    const used = colourCounts(art.cells);
    const head = `Pixel art ${art.cols} × ${art.rows}, ${used.length} ${used.length === 1 ? 'colour' : 'colours'}`;
    const rows = [];
    if (used.length > SYMBOLS.length) {
      for (let y = 0; y < art.rows; y++) rows.push(art.cells.slice(y * art.cols, (y + 1) * art.cols).map(c => c || '-').join(','));
      return [head, '- = empty; each square is its colour code', ''].concat(rows).join('\n');
    }
    const sym = new Map(used.map((u, i) => [u.color, SYMBOLS[i]]));
    for (let y = 0; y < art.rows; y++) rows.push(art.cells.slice(y * art.cols, (y + 1) * art.cols).map(c => (c ? sym.get(c) : '.')).join(''));
    return [head, '. = empty'].concat(used.map((u, i) => `${SYMBOLS[i]} = ${u.color}`), ['']).concat(rows).join('\n');
  }

  /** The PNG pixels: one pixel per square over the background, then enlarged `scale` times (nearest neighbour). */
  function exportImage(art, scale, background) {
    let img = L.cellsImage(art.cols, art.rows, art.cells);
    if (background) img = L.imageFlatten(img, background);
    return L.scaleNearest(img, scale);
  }

  const spec = {
    inputs: [
      { id: 'art', label: 'Your pixel art', type: 'draw', grid: { size: 16, sizes: [8, 12, 16, 24, 32, 48, 64] }, colors: PALETTE, customColor: true, eraser: true, fill: true,
        help: 'Tap a square to colour it or drag across squares. Fill colours every touching square of the same colour.' },
      { id: 'scale', label: 'PNG pixels per square', type: 'number', value: '16', help: '1 gives one pixel per square; 16 makes a 16 × 16 grid 256 pixels wide.' },
      { id: 'background', label: 'Empty squares in the PNG', type: 'select', value: 'transparent', options: Object.keys(BACKGROUNDS).map(k => ({ value: k, label: BACKGROUNDS[k] })) },
      { id: 'bgColor', label: 'Background colour', type: 'color', value: '#ffffff', help: 'Used when empty squares are "The colour below".' }
    ],
    compute(v) {
      const scale = L.num(v.scale, 'pixels per square', { integer: true, min: 1, max: 64 });
      const bgKind = v.background === undefined || v.background === '' ? 'transparent' : v.background;
      L.choice(BACKGROUNDS, bgKind, 'background');
      const bg = bgKind === 'white' ? [255, 255, 255] : bgKind === 'custom' ? L.parseHexColor(v.bgColor, 'the background colour') : null;
      const art = L.drawingInput(v.art, 'the pixel art');
      if (art && !art.grid) L.fail('Could not read the pixel art. Press Clear and draw it again.');
      if (art && (art.cols < 8 || art.cols > 64 || art.rows < 8 || art.rows > 64)) L.fail('The grid must be from 8 to 64 squares on each side.');
      const cols = art ? art.cols : 16, rows = art ? art.rows : 16;
      if (cols * scale > MAX_SIDE || rows * scale > MAX_SIDE) L.fail(`A ${cols} × ${rows} grid at ${scale} pixels per square would be ${L.fmt(cols * scale, 0)} pixels wide. Keep it to ${L.fmt(MAX_SIDE, 0)}: use at most ${Math.floor(MAX_SIDE / Math.max(cols, rows))} pixels per square.`);
      const bgText = bgKind === 'custom' ? L.toHex(bg) : BACKGROUNDS[bgKind];
      const filled = art ? art.cells.filter(Boolean).length : 0;
      if (!art || !filled) {
        return { items: [{ label: 'Pixel art', value: 'Tap squares on the grid to colour them' }, { label: 'Grid', value: `${cols} × ${rows} squares` },
          { label: 'PNG', value: `${L.fmt(cols * scale, 0)} × ${L.fmt(rows * scale, 0)} pixels` }], note: 'Nothing is saved or uploaded: export before closing the page.' };
      }
      const img = exportImage(art, scale, bg);
      const used = colourCounts(art.cells);
      const lettered = used.length <= SYMBOLS.length;
      return {
        image: { width: img.width, height: img.height, data: img.data, format: 'image/png', filename: `pixel-art-${cols}x${rows}`, alt: 'Your pixel art', caption: `${scale} pixels per square, ${bgText.toLowerCase()} background` },
        items: [
          { label: 'PNG', value: `${L.fmt(img.width, 0)} × ${L.fmt(img.height, 0)} pixels` },
          { label: 'Grid', value: `${cols} × ${rows} squares` },
          { label: 'Squares coloured', value: `${L.fmt(filled, 0)} of ${L.fmt(cols * rows, 0)}` },
          { label: 'Colours used', value: L.fmt(used.length, 0) }
        ],
        text: gridText(art), filename: `pixel-art-${cols}x${rows}.txt`,
        table: { caption: 'Colours', columns: lettered ? ['Letter', 'Colour', 'Squares'] : ['Colour', 'Squares'], rows: used.map((u, i) => (lettered ? [SYMBOLS[i], u.color, u.count] : [u.color, u.count])) },
        note: 'The PNG is enlarged by repeating pixels (nearest neighbour), so squares stay sharp. Nothing is saved or uploaded: export before closing the page.'
      };
    }
  };
  return { meta, spec, gridText, colourCounts, exportImage, PALETTE };
});
