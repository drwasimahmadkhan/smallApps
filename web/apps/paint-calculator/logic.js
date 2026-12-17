(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'paint-calculator', name: 'Paint Calculator', tagline: 'How much paint a room needs',
    features: ['Walls from room length, width and height, in metres or feet', 'Takes off doors and windows', 'Ceiling optional, any number of coats', 'Litres and number of tins to buy'] };
  function wallArea(l, w, h, doors, windows) { return Math.max(0, 2 * (l + w) * h - doors * 1.9 - windows * 1.5); }
  /**
   * Tins to buy: the smallest total volume that covers `litres`, then the fewest tins.
   * Works in centilitres with a bounded table, so large jobs stay fast; very large jobs take
   * the biggest tins for the bulk and optimise only the last 200 litres.
   */
  function tins(litres, sizes) {
    const cl = [...new Set(sizes.map(x => Math.round(x * 100)))].filter(x => x > 0).sort((a, b) => b - a);
    if (!cl.length) L.fail('Enter at least one tin size.');
    let need = Math.max(0, Math.ceil(litres * 100 - 1e-6)), bulk = 0;
    if (need > 20000) { bulk = Math.floor((need - 20000) / cl[0]); need -= bulk * cl[0]; }
    const top = need + cl[0], count = new Array(top + 1).fill(Infinity), from = new Array(top + 1).fill(-1);
    count[0] = 0;
    for (let a = 1; a <= top; a++) {
      for (let k = 0; k < cl.length; k++) {
        if (cl[k] <= a && count[a - cl[k]] + 1 < count[a]) { count[a] = count[a - cl[k]] + 1; from[a] = k; }
      }
    }
    let a = need; while (a <= top && count[a] === Infinity) a++;
    const pick = cl.map(() => 0); pick[0] += bulk;
    for (let x = a; x > 0; x -= cl[from[x]]) pick[from[x]]++;
    return pick.map((n, k) => [cl[k] / 100, n]).filter(x => x[1] > 0);
  }
  const UNITS = { m: 1, ft: 0.3048 };
  const spec = {
    inputs: [
      { id: 'unit', label: 'Room measured in', type: 'select', value: 'm', options: [{ value: 'm', label: 'Metres' }, { value: 'ft', label: 'Feet' }] },
      { id: 'l', label: 'Room length', type: 'number', value: '4' },
      { id: 'w', label: 'Room width', type: 'number', value: '3.5' },
      { id: 'h', label: 'Wall height', type: 'number', value: '2.7' },
      { id: 'doors', label: 'Doors', type: 'number', value: '1' },
      { id: 'windows', label: 'Windows', type: 'number', value: '1' },
      { id: 'ceiling', label: 'Paint the ceiling too', type: 'checkbox', value: false },
      { id: 'coats', label: 'Coats', type: 'number', value: '2' },
      { id: 'cover', label: 'Coverage per litre per coat (m², see the tin)', type: 'number', value: '10' },
      { id: 'sizes', label: 'Tin sizes you can buy (litres)', type: 'text', value: '1, 4, 10' }
    ],
    compute(v) {
      const unit = v.unit === undefined || v.unit === '' ? 'm' : v.unit, f = L.choice(UNITS, unit, 'unit'), ft = unit === 'ft';
      // Limits are the same room sizes in either unit: 0.3 to 100 m long, 1 to 20 m high.
      const l = L.num(v.l, 'Length', ft ? { min: 1, max: 328 } : { min: 0.3, max: 100 }) * f, w = L.num(v.w, 'Width', ft ? { min: 1, max: 328 } : { min: 0.3, max: 100 }) * f;
      const h = L.num(v.h, 'Height', ft ? { min: 3.3, max: 65 } : { min: 1, max: 20 }) * f;
      const doors = L.num(v.doors || '0', 'Doors', { integer: true, min: 0, max: 50 }), windows = L.num(v.windows || '0', 'Windows', { integer: true, min: 0, max: 50 });
      const coats = L.num(v.coats, 'Coats', { integer: true, min: 1, max: 5 }), cover = L.num(v.cover, 'Coverage', { min: 1, max: 30 });
      const sizes = String(v.sizes === undefined ? '' : v.sizes).split(/[,;\s]+/).filter(Boolean).map(x => L.num(x, 'Tin size', { min: 0.1, max: 50 }));
      if (!sizes.length) L.fail('Enter at least one tin size.');
      if (sizes.length > 8) L.fail('Enter at most 8 tin sizes.');
      const ceilingOn = v.ceiling === true || v.ceiling === 'true' || v.ceiling === 'on';
      const walls = wallArea(l, w, h, doors, windows), ceil = ceilingOn ? l * w : 0, area = walls + ceil;
      if (area <= 0) L.fail('Doors and windows take up all the wall area. Please check the numbers.');
      const litres = area * coats / cover * 1.1, buy = tins(litres, sizes);
      const bought = buy.reduce((t, [s, n]) => t + s * n, 0);
      return { items: [{ label: 'Paint needed', value: L.fmt(litres, 1) + ' litres', highlight: true }, { label: 'Buy', value: buy.map(([s, n]) => `${L.fmtSmart(n)} × ${L.fmtSmart(s)} L`).join(' + ') },
        { label: 'Area to paint', value: L.fmt(area, 1) + ' m²' + (ft ? ` (${L.fmt(area / 0.09290304, 0)} sq ft)` : '') + (ceil ? ` (walls ${L.fmt(walls, 1)} + ceiling ${L.fmt(ceil, 1)})` : '') },
        { label: 'You will have left over', value: L.fmt(Math.max(0, bought - litres), 1) + ' litres' }],
        note: 'Includes 10% extra for touch-ups. A standard door is about 1.9 m² and a window about 1.5 m². Rough or new plaster can need a primer first.' };
    }
  };
  return { meta, spec, wallArea, tins };
});
