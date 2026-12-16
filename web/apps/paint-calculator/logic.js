(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'paint-calculator', name: 'Paint Calculator', tagline: 'How much paint a room needs',
    features: ['Walls from room length, width and height', 'Takes off doors and windows', 'Ceiling optional, any number of coats', 'Litres and number of tins to buy'] };
  function wallArea(l, w, h, doors, windows) { return Math.max(0, 2 * (l + w) * h - doors * 1.9 - windows * 1.5); }
  function tins(litres, sizes) {
    // cheapest-in-volume mix: fewest litres left over, using the given tin sizes
    const s = sizes.slice().sort((a, b) => b - a); let best = null;
    const max = Math.ceil(litres / s[s.length - 1]) + 1;
    (function go(i, left, pick) {
      if (i === s.length) { if (left <= 1e-9) { const total = pick.reduce((t, n, k) => t + n * s[k], 0), count = pick.reduce((a, b) => a + b, 0); if (!best || total < best.total - 1e-9 || (Math.abs(total - best.total) < 1e-9 && count < best.count)) best = { total, count, pick: pick.slice() }; } return; }
      for (let n = 0; n <= max; n++) { pick.push(n); go(i + 1, left - n * s[i], pick); pick.pop(); if (left - n * s[i] <= 1e-9) break; }
    })(0, litres, []);
    return best.pick.map((n, k) => [s[k], n]).filter(x => x[1] > 0);
  }
  const spec = {
    inputs: [
      { id: 'l', label: 'Room length (m)', type: 'number', value: '4' },
      { id: 'w', label: 'Room width (m)', type: 'number', value: '3.5' },
      { id: 'h', label: 'Wall height (m)', type: 'number', value: '2.7' },
      { id: 'doors', label: 'Doors', type: 'number', value: '1' },
      { id: 'windows', label: 'Windows', type: 'number', value: '1' },
      { id: 'ceiling', label: 'Paint the ceiling too', type: 'checkbox', value: false },
      { id: 'coats', label: 'Coats', type: 'number', value: '2' },
      { id: 'cover', label: 'Coverage per litre per coat (m², see the tin)', type: 'number', value: '10' },
      { id: 'sizes', label: 'Tin sizes you can buy (litres)', type: 'text', value: '1, 4, 10' }
    ],
    compute(v) {
      const l = L.num(v.l, 'Length', { min: 0.3, max: 100 }), w = L.num(v.w, 'Width', { min: 0.3, max: 100 }), h = L.num(v.h, 'Height', { min: 1, max: 20 });
      const doors = L.num(v.doors || '0', 'Doors', { integer: true, min: 0, max: 50 }), windows = L.num(v.windows || '0', 'Windows', { integer: true, min: 0, max: 50 });
      const coats = L.num(v.coats, 'Coats', { integer: true, min: 1, max: 5 }), cover = L.num(v.cover, 'Coverage', { min: 1, max: 30 });
      const sizes = String(v.sizes).split(/[,;\s]+/).filter(Boolean).map(x => L.num(x, 'Tin size', { min: 0.1, max: 50 }));
      if (!sizes.length) L.fail('Enter at least one tin size.');
      const walls = wallArea(l, w, h, doors, windows), ceil = v.ceiling ? l * w : 0, area = walls + ceil;
      if (area <= 0) L.fail('Doors and windows take up all the wall area. Please check the numbers.');
      const litres = area * coats / cover * 1.1, buy = tins(litres, [...new Set(sizes)]);
      return { items: [{ label: 'Paint needed', value: L.fmt(litres, 1) + ' litres', highlight: true }, { label: 'Buy', value: buy.map(([s, n]) => `${n} × ${L.fmtSmart(s)} L`).join(' + ') }, { label: 'Area to paint', value: L.fmt(area, 1) + ' m²' }],
        note: 'Includes 10% extra for touch-ups. A standard door is about 1.9 m² and a window about 1.5 m². Rough or new plaster can need a primer first.' };
    }
  };
  return { meta, spec, wallArea, tins };
});
