(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'construction-material-estimator', name: 'Construction Material Estimator', tagline: 'Bricks, cement and sand for a wall',
    features: ['Half-brick, one-brick and one-and-a-half-brick walls', 'Takes off doors and windows', 'Mortar 1:3 to 1:6 with cement bags and sand in cft', 'Cost from your own local prices'] };

  // Standard Pakistani brick 9 x 4.5 x 3 in, laid with 3/8 in (about 10 mm) mortar joints.
  const BRICK = { l: 9, w: 4.5, h: 3, joint: 0.375 };
  const BRICK_CFT = BRICK.l * BRICK.w * BRICK.h / 1728;
  const DRY_FACTOR = 1.33; // dry mortar materials shrink about a third when water is added
  const BAG_CFT = 50 / 1440 * 35.3146667; // a 50 kg bag of cement at 1,440 kg per cubic metre = 1.226 cft
  const THICK = { '4.5': 'Half brick (4.5 in)', '9': 'One brick (9 in)', '13.5': 'One and a half brick (13.5 in)' };
  const RATIOS = { '1:3': 3, '1:4': 4, '1:5': 5, '1:6': 6 };

  /**
   * Materials for a wall: lengths in feet, thickness in inches, wastage as a fraction.
   * Bricks are counted from the wall face: each half-brick leaf needs one brick per
   * (9 + joint) x (3 + joint) sq in of face, and a 9 in wall is two leaves with a joint between them.
   */
  function estimate(lengthFt, heightFt, thickIn, openingsSqft, sandParts, wastage) {
    const area = lengthFt * heightFt - openingsSqft;
    if (area <= 0) L.fail('Doors and windows take up the whole wall. Please check the openings.');
    const leaves = Math.round(thickIn / BRICK.w);
    const volume = area * thickIn / 12; // nominal, as brickwork is measured and billed
    const bricks = area * leaves * 144 / ((BRICK.l + BRICK.joint) * (BRICK.h + BRICK.joint));
    const actualThickIn = leaves * BRICK.w + (leaves - 1) * BRICK.joint;
    const wet = area * actualThickIn / 12 - bricks * BRICK_CFT;
    const dry = wet * DRY_FACTOR * (1 + wastage);
    const cementCft = dry / (1 + sandParts);
    return { area, volume, bricks, bricksToBuy: Math.ceil(bricks * (1 + wastage) - 1e-9), wet, dry, cementCft, bags: cementCft / BAG_CFT, sandCft: dry * sandParts / (1 + sandParts) };
  }

  const spec = {
    inputs: [
      { id: 'length', label: 'Wall length (ft)', type: 'number', value: '10' },
      { id: 'height', label: 'Wall height (ft)', type: 'number', value: '10' },
      { id: 'thick', label: 'Wall thickness', type: 'select', value: '9', options: Object.keys(THICK).map(k => ({ value: k, label: THICK[k] })) },
      { id: 'openings', label: 'Doors and windows area (sq ft)', type: 'number', value: '0', help: 'A door is about 3 x 7 = 21 sq ft; a window 4 x 4 = 16 sq ft.' },
      { id: 'ratio', label: 'Mortar mix (cement : sand)', type: 'select', value: '1:6', options: Object.keys(RATIOS).map(k => ({ value: k, label: k })) },
      { id: 'waste', label: 'Wastage (%)', type: 'number', value: '5' },
      { id: 'brickPrice', label: 'Bricks, Rs per 1,000 (example)', type: 'number', value: '17000' },
      { id: 'cementPrice', label: 'Cement, Rs per 50 kg bag (example)', type: 'number', value: '1450' },
      { id: 'sandPrice', label: 'Sand, Rs per cft (example)', type: 'number', value: '60' }
    ],
    compute(v) {
      const len = L.num(v.length, 'Wall length', { positive: true, max: 10000 });
      const ht = L.num(v.height, 'Wall height', { positive: true, max: 200 });
      L.choice(THICK, v.thick, 'wall thickness');
      const thick = Number(v.thick);
      const open = L.num(v.openings, 'Doors and windows area', { min: 0, max: 2000000 });
      const sand = L.choice(RATIOS, v.ratio, 'mortar mix');
      const waste = L.num(v.waste, 'Wastage', { min: 0, max: 50 }) / 100;
      const pb = L.num(v.brickPrice, 'Brick price', { min: 0, max: 1e7 }), pc = L.num(v.cementPrice, 'Cement price', { min: 0, max: 1e6 }), ps = L.num(v.sandPrice, 'Sand price', { min: 0, max: 1e5 });
      const e = estimate(len, ht, thick, open, sand, waste);
      const bagsToBuy = Math.ceil(e.bags - 1e-9);
      const cost = [e.bricksToBuy / 1000 * pb, bagsToBuy * pc, e.sandCft * ps];
      const total = L.sum(cost);
      return {
        items: [
          { label: 'Bricks to buy', value: e.bricksToBuy.toLocaleString('en-US'), highlight: true },
          { label: 'Cement', value: `${bagsToBuy.toLocaleString('en-US')} bags (${L.fmt(e.bags, 2)} exactly)` },
          { label: 'Sand', value: L.fmt(e.sandCft, 1) + ' cft' },
          { label: 'Brickwork volume', value: `${L.fmt(e.volume, 2)} cft (${L.fmt(e.area, 1)} sq ft of wall)` },
          { label: 'Wet mortar', value: L.fmt(e.wet, 2) + ' cft' },
          { label: 'Estimated cost', value: total > 0 ? 'Rs ' + L.fmt(total, 0) : '—' }
        ],
        table: { caption: 'Cost breakdown (your prices)', columns: ['Material', 'Quantity', 'Cost (Rs)'], rows: [
          ['Bricks', e.bricksToBuy.toLocaleString('en-US'), L.fmt(cost[0], 0)], ['Cement (50 kg bags)', String(bagsToBuy), L.fmt(cost[1], 0)],
          ['Sand (cft)', L.fmt(e.sandCft, 1), L.fmt(cost[2], 0)], ['Total', '', L.fmt(total, 0)]] },
        note: 'Assumes 9 x 4.5 x 3 in bricks with 3/8 in joints (4.55 bricks per sq ft of face for each half-brick leaf, about 910 per 100 sq ft of 9 in wall), dry mortar = wet x 1.33, and 1 bag = 1.226 cft. Prices are examples: type your local rates. Plaster, foundations and labour are not included.'
      };
    }
  };
  return { meta, spec, estimate };
});
