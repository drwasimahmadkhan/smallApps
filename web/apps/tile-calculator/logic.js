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
      const f = v.unit === 'ft' ? 0.3048 : 1, t = v.tunit === 'in' ? 0.0254 : 0.01;
      const area = L.num(v.l, 'Length', { min: 0.1, max: 1000 }) * f * L.num(v.w, 'Width', { min: 0.1, max: 1000 }) * f;
      const tile = L.num(v.tl, 'Tile length', { min: 1, max: 400 }) * t * L.num(v.tw, 'Tile width', { min: 1, max: 400 }) * t;
      const n = tilesNeeded(area, tile, Number(v.waste)), per = L.optionalNum(v.box, null), price = L.optionalNum(v.price, null);
      const items = [{ label: 'Tiles needed', value: L.fmtSmart(n), highlight: true }, { label: 'Area', value: `${L.fmt(area, 2)} m² (${L.fmt(area / 0.09290304, 1)} sq ft)` }];
      if (per !== null) {
        if (per < 1 || !Number.isInteger(per)) L.fail('Tiles per box must be a whole number.');
        const boxes = Math.ceil(n / per); items.push({ label: 'Boxes', value: `${boxes} (${boxes * per} tiles)` });
        if (price !== null) items.push({ label: 'Cost', value: L.fmtSmart(boxes * price, 2) });
      }
      return { items, note: 'Buy all boxes from the same batch: shade can differ between batches. Keep a few spare tiles for future repairs.' };
    }
  };
  return { meta, spec, tilesNeeded };
});
