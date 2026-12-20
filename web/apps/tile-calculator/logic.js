(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'tile-calculator', name: 'Tile Calculator', tagline: 'Tiles and boxes for a floor or wall',
    features: ['Area in metres or feet', 'Tile size in cm or inches', 'Extra for cutting and breakage', 'Number of boxes and total cost'] };
  function tilesNeeded(areaM2, tileM2, wastePct) { return Math.ceil(areaM2 / tileM2 * (1 + wastePct / 100) - 1e-9); }
  const spec = {
    inputs: [
      { id: 'unit', label: 'Room measured in', type: 'select', value: 'm', options: [{ value: 'm', label: 'Metres' }, { value: 'ft', label: 'Feet' }] },
      { id: 'l', label: 'Length', type: 'number', value: '4' },
      { id: 'w', label: 'Width (or wall height)', type: 'number', value: '3' },
      { id: 'tunit', label: 'Tile size in', type: 'select', value: 'cm', options: [{ value: 'cm', label: 'Centimetres' }, { value: 'in', label: 'Inches' }] },
      { id: 'tl', label: 'Tile length', type: 'number', value: '60' },
      { id: 'tw', label: 'Tile width', type: 'number', value: '60' },
      { id: 'waste', label: 'Extra for cuts and breakage (%)', type: 'select', value: '10', options: [{ value: '5', label: '5% (simple room, straight lay)' }, { value: '10', label: '10% (normal)' }, { value: '15', label: '15% (diagonal or many corners)' }] },
      { id: 'box', label: 'Tiles per box (optional)', type: 'number', value: '4' },
      { id: 'price', label: 'Price per box (optional)', type: 'number', value: '' }
    ],
    compute(v) {
      if (v.unit !== 'm' && v.unit !== 'ft') L.fail('Choose metres or feet for the room.');
      if (v.tunit !== 'cm' && v.tunit !== 'in') L.fail('Choose centimetres or inches for the tile.');
      if (!['5', '10', '15'].includes(String(v.waste))) L.fail('Choose how much extra to allow.');
      const f = v.unit === 'ft' ? 0.3048 : 1, t = v.tunit === 'in' ? 0.0254 : 0.01;
      const lm = L.num(v.l, 'Length', { min: 0.1, max: 1000 }) * f, wm = L.num(v.w, 'Width', { min: 0.1, max: 1000 }) * f;
      const tlm = L.num(v.tl, 'Tile length', { min: 1, max: 400 }) * t, twm = L.num(v.tw, 'Tile width', { min: 1, max: 400 }) * t;
      const area = lm * wm, tile = tlm * twm;
      const opt = (x, label, o) => (x === undefined || x === null || String(x).trim() === '') ? null : L.num(x, label, o);
      const n = tilesNeeded(area, tile, Number(v.waste));
      const per = opt(v.box, 'Tiles per box', { min: 1, max: 1000, integer: true }), price = opt(v.price, 'Price per box', { min: 0, max: 1e9 });
      if (price !== null && per === null) L.fail('Enter the number of tiles per box to work out the cost (or clear the price).');
      // Straight lay with the tile edges along the room edges: whole rows and columns, counting cut pieces as full tiles.
      const grid = Math.min(Math.ceil(lm / tlm - 1e-9) * Math.ceil(wm / twm - 1e-9), Math.ceil(lm / twm - 1e-9) * Math.ceil(wm / tlm - 1e-9));
      const items = [{ label: 'Tiles needed', value: L.fmtSmart(n), highlight: true }, { label: 'Area', value: `${L.fmt(area, 2)} m² (${L.fmt(area / 0.09290304, 1)} sq ft)` }];
      if (per !== null) {
        const boxes = Math.ceil(n / per); items.push({ label: 'Boxes', value: `${L.fmtSmart(boxes)} (${L.fmtSmart(boxes * per)} tiles)` });
        if (price !== null) items.push({ label: 'Cost', value: L.fmtSmart(boxes * price, 2) }, { label: 'Cost per m²', value: L.fmtSmart(boxes * price / area, 2) });
      }
      items.push({ label: 'Straight-lay check (rows × columns)', value: L.fmtSmart(grid) + ' tiles, counting each cut piece as a whole tile' });
      if (grid > n) items.push({ label: 'Warning', value: `The rows-and-columns count (${L.fmtSmart(grid)}) is higher than the estimate. In a small room the cut pieces often cannot be reused, so buy for ${L.fmtSmart(grid)} tiles.` });
      return { items, note: 'Buy all boxes from the same batch: shade can differ between batches. Keep a few spare tiles for future repairs.' };
    }
  };
  return { meta, spec, tilesNeeded };
});
