(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'photo-collage-maker', name: 'Photo Collage Maker', tagline: 'Simple grid collages',
    features: ['Puts up to 9 photos in a neat grid: side by side, stacked, 2 × 2, 3 × 2, 2 × 3 or 3 × 3, or picked for you from the number of photos',
      'Sizes for Instagram posts and stories, Facebook and WhatsApp status, a 6 × 4 inch print or an A4 page',
      'Fill each box (cropped from the centre) or fit the whole photo inside it; spacing and background colour of your choice',
      'Made in your browser and saved as JPEG or PNG; photos are never uploaded']
  };

  const SIZES = {
    square: { label: 'Square post 1080 × 1080 (Instagram, Facebook)', w: 1080, h: 1080 },
    portrait: { label: 'Portrait post 1080 × 1350 (Instagram 4:5)', w: 1080, h: 1350 },
    story: { label: 'Story or status 1080 × 1920 (9:16)', w: 1080, h: 1920 },
    landscape: { label: 'Landscape 1920 × 1080 (16:9)', w: 1920, h: 1080 },
    print: { label: '6 × 4 inch print at 300 dpi, 1800 × 1200', w: 1800, h: 1200 },
    a4: { label: 'A4 page at 300 dpi, 2480 × 3508', w: 2480, h: 3508 }
  };
  const GRIDS = {
    auto: 'Pick from the number of photos', '2x1': '2 side by side', '1x2': '2 stacked', '3x1': '3 in a row', '1x3': '3 stacked',
    '2x2': '2 × 2 (4 photos)', '3x2': '3 across, 2 down (6 photos)', '2x3': '2 across, 3 down (6 photos)', '3x3': '3 × 3 (9 photos)'
  };
  const FITS = { fill: 'Fill each box (crops the edges)', fit: 'Fit the whole photo (leaves margins)' };
  const FORMATS = { 'image/jpeg': 'JPEG (smaller)', 'image/png': 'PNG (sharpest)' };
  const SLOTS = 9;

  /**
   * The grid for n photos on a W × H collage: the fewest empty boxes first, then the boxes closest to square
   * (smallest |log(box width / box height)|); a tie keeps the earlier grid in GRIDS.
   */
  function autoGrid(n, W, H) {
    let best = null;
    for (const key of ['1x1'].concat(Object.keys(GRIDS).filter(k => k !== 'auto'))) {
      const cols = +key[0], rows = +key[2], empty = cols * rows - n;
      if (empty < 0) continue;
      const shape = Math.abs(Math.log((W / cols) / (H / rows)));
      if (!best || empty < best.empty || (empty === best.empty && shape < best.shape - 1e-9)) best = { cols, rows, empty, shape };
    }
    return { cols: best.cols, rows: best.rows };
  }

  /**
   * Edges of the boxes along one side of length `len` cut into n boxes, with `gap` pixels between boxes and
   * around the outside. Spare pixels from rounding go to the later boxes, so the boxes tile exactly.
   */
  function edges(len, n, gap) {
    const avail = len - gap * (n + 1);
    const out = [];
    for (let i = 0; i < n; i++) out.push({ start: gap * (i + 1) + Math.floor(i * avail / n), size: Math.floor((i + 1) * avail / n) - Math.floor(i * avail / n) });
    return out;
  }

  /** Every box, row by row: { x, y, w, h }. */
  function boxes(W, H, cols, rows, gap) {
    if (W - gap * (cols + 1) < cols * 20 || H - gap * (rows + 1) < rows * 20) L.fail('The spacing is too wide for this grid: lower it so each box is at least 20 pixels.');
    const xs = edges(W, cols, gap), ys = edges(H, rows, gap), out = [];
    for (const y of ys) for (const x of xs) out.push({ x: x.start, y: y.start, w: x.size, h: y.size });
    return out;
  }

  /** Draws a photo into a box: 'fill' crops the centre to the box's shape, 'fit' shows it whole, centred. */
  function place(out, img, box, how) {
    if (how === 'fill') {
      const c = L.coverCrop(img.width, img.height, box.w, box.h, 0.5, 0.5);
      L.imageDraw(out, L.imageResize(L.imageCrop(img, c.x, c.y, c.width, c.height), box.w, box.h), box.x, box.y);
      return c;
    }
    const f = L.fitRatio(box.w, box.h, img.width, img.height);
    L.imageDraw(out, L.imageResize(img, f.width, f.height), box.x + Math.floor((box.w - f.width) / 2), box.y + Math.floor((box.h - f.height) / 2));
    return { x: 0, y: 0, width: img.width, height: img.height };
  }

  const inputs = [];
  for (let i = 1; i <= SLOTS; i++) inputs.push({ id: 'p' + i, label: i === 1 ? 'Photo 1' : `Photo ${i} (optional)`, type: 'image' });
  inputs.push(
    { id: 'size', label: 'Collage size', type: 'select', value: 'square', options: Object.keys(SIZES).map(k => ({ value: k, label: SIZES[k].label })) },
    { id: 'grid', label: 'Grid', type: 'select', value: 'auto', options: Object.keys(GRIDS).map(k => ({ value: k, label: GRIDS[k] })) },
    { id: 'fit', label: 'Photos in their boxes', type: 'select', value: 'fill', options: Object.keys(FITS).map(k => ({ value: k, label: FITS[k] })) },
    { id: 'gap', label: 'Spacing between photos (pixels, 0-100)', type: 'number', value: '12' },
    { id: 'background', label: 'Background and spacing colour', type: 'color', value: '#ffffff' },
    { id: 'format', label: 'Save as', type: 'select', value: 'image/jpeg', options: Object.keys(FORMATS).map(k => ({ value: k, label: FORMATS[k] })) }
  );

  const spec = {
    inputs,
    compute(v) {
      const photos = [];
      for (let i = 1; i <= SLOTS; i++) { const im = L.imageInput(v['p' + i], 'photo ' + i); if (im) photos.push({ img: im, slot: i }); }
      const size = L.choice(SIZES, v.size, 'collage size');
      const gridKey = L.choice(GRIDS, v.grid, 'grid') && v.grid;
      const how = L.choice(FITS, v.fit, 'photo fit') && v.fit;
      const gap = L.num(v.gap, 'spacing', { integer: true, min: 0, max: 100 });
      const bg = L.parseHexColor(v.background, 'the background colour');
      const format = L.choice(FORMATS, v.format, 'file type') && v.format;
      const W = size.w, H = size.h;
      const n = Math.max(1, photos.length);
      const g = gridKey === 'auto' ? autoGrid(n, W, H) : { cols: +gridKey[0], rows: +gridKey[2] };
      const cells = boxes(W, H, g.cols, g.rows, gap);
      if (photos.length > cells.length) L.fail(`The ${GRIDS[gridKey]} grid has ${cells.length} boxes but you chose ${photos.length} photos. Pick a bigger grid or "Pick from the number of photos".`);
      const first = cells[0];
      const items = [
        { label: 'Collage', value: `${L.fmt(W, 0)} × ${L.fmt(H, 0)} pixels, ${g.cols} across × ${g.rows} down` },
        { label: 'Each box', value: `about ${first.w} × ${first.h} pixels` },
        { label: 'Photos placed', value: `${photos.length} of ${cells.length} boxes` }
      ];
      if (!photos.length) {
        items[2].value = 'none yet: choose photos above';
        return { items, table: { caption: 'Boxes in the grid (pixels from the top-left corner)', columns: ['Box', 'Left', 'Top', 'Width', 'Height'], rows: cells.map((c, i) => [i + 1, c.x, c.y, c.w, c.h]) } };
      }
      const out = L.imageNew(W, H, bg.concat(255));
      const notes = [];
      const rows = photos.map(({ img, slot }, i) => {
        const c = place(out, img, cells[i], how);
        const scale = how === 'fill' ? cells[i].w / c.width : Math.min(cells[i].w / img.width, cells[i].h / img.height);
        if (scale > 1.5) notes.push(`Photo ${slot} (${img.width} × ${img.height}) is enlarged ${L.fmt(scale, 1)} times and may look soft.`);
        const kept = how === 'fill' ? Math.round(c.width * c.height / (img.width * img.height) * 100) : 100;
        return [slot, img.name || 'photo', `${img.width} × ${img.height}`, `${cells[i].w} × ${cells[i].h} at ${cells[i].x}, ${cells[i].y}`, kept + '%'];
      });
      if (photos.length < cells.length) notes.push(`${cells.length - photos.length} box${cells.length - photos.length > 1 ? 'es are' : ' is'} empty and show${cells.length - photos.length > 1 ? '' : 's'} the background colour.`);
      const final = format === 'image/jpeg' ? L.imageFlatten(out, bg) : out;
      return {
        image: { width: W, height: H, data: final.data, format, quality: 0.92, filename: 'collage-' + v.size, caption: `${g.cols} × ${g.rows} grid` },
        items,
        table: { caption: 'Where each photo went', columns: ['Photo', 'File', 'Original size', 'Box (size at left, top)', 'Share of the photo shown'], rows },
        note: notes.concat(['Photos fill the boxes in order, row by row; empty photo slots are skipped. Filled boxes are cropped from the centre.']).join(' ')
      };
    }
  };
  return { meta, spec, autoGrid, edges, boxes, SIZES };
});
