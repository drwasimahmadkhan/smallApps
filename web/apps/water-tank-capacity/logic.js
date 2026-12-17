(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'water-tank-capacity', name: 'Water Tank Capacity', tagline: 'Capacity of round and rectangular tanks',
    features: ['Rectangular tanks, upright round tanks and round tanks lying on their side', 'Feet, inches, metres or centimetres', 'Litres, gallons (UK and US) and cubic feet', 'Water in the tank now from its depth, and time to fill with your pump'] };

  const UNITS = { ft: { label: 'Feet', m: 0.3048, max: 200 }, in: { label: 'Inches', m: 0.0254, max: 2400 }, m: { label: 'Metres', m: 1, max: 60 }, cm: { label: 'Centimetres', m: 0.01, max: 6000 } };
  const SHAPES = { rect: 'Rectangular (box)', vcyl: 'Round, standing upright', hcyl: 'Round, lying on its side' };
  const L_PER_UK_GAL = 4.54609, L_PER_US_GAL = 3.785411784, L_PER_CFT = 28.316846592;

  /** Cross-section area (m²) of water `h` deep in a lying round tank of radius r: a circular segment. */
  function segment(r, h) {
    if (h <= 0) return 0;
    if (h >= 2 * r) return Math.PI * r * r;
    return r * r * Math.acos((r - h) / r) - (r - h) * Math.sqrt(2 * r * h - h * h);
  }

  /** Full volume and the volume at a water depth, both in cubic metres (sizes already in metres). */
  function volumes(shape, d) {
    if (shape === 'rect') return { full: d.len * d.wid * d.ht, now: d.len * d.wid * d.depth, deepest: d.ht };
    if (shape === 'vcyl') { const a = Math.PI * d.dia * d.dia / 4; return { full: a * d.ht, now: a * d.depth, deepest: d.ht }; }
    const r = d.dia / 2;
    return { full: Math.PI * r * r * d.len, now: segment(r, d.depth) * d.len, deepest: d.dia };
  }

  function hm(minutes) {
    const t = Math.round(minutes);
    const h = Math.floor(t / 60), m = t % 60;
    return h ? `${h.toLocaleString('en-US')} h ${m} min` : `${m} min`;
  }

  const spec = {
    inputs: [
      { id: 'shape', label: 'Tank shape', type: 'select', value: 'rect', options: Object.keys(SHAPES).map(k => ({ value: k, label: SHAPES[k] })) },
      { id: 'units', label: 'Measured in', type: 'select', value: 'ft', options: Object.keys(UNITS).map(k => ({ value: k, label: UNITS[k].label })) },
      { id: 'len', label: 'Length (box, or round tank on its side)', type: 'number', value: '5' },
      { id: 'wid', label: 'Width (box only)', type: 'number', value: '4' },
      { id: 'ht', label: 'Height (box, or upright round tank)', type: 'number', value: '4' },
      { id: 'dia', label: 'Diameter (round tanks only)', type: 'number', value: '4' },
      { id: 'depth', label: 'Water depth now (blank if full)', type: 'number', value: '', help: 'Measure from the bottom of the inside to the water surface.' },
      { id: 'flow', label: 'Pump flow (litres per minute, 0 to skip)', type: 'number', value: '40', help: 'Example: a small 0.5 to 1 hp house pump often gives 30 to 60 litres a minute.' }
    ],
    compute(v) {
      L.choice(SHAPES, v.shape, 'tank shape');
      const shape = v.shape;
      const u = L.choice(UNITS, v.units, 'unit');
      const size = (x, label) => L.num(x, label, { positive: true, max: u.max }) * u.m;
      const d = { len: 0, wid: 0, ht: 0, dia: 0 };
      if (shape === 'rect') { d.len = size(v.len, 'Length'); d.wid = size(v.wid, 'Width'); d.ht = size(v.ht, 'Height'); }
      else if (shape === 'vcyl') { d.dia = size(v.dia, 'Diameter'); d.ht = size(v.ht, 'Height'); }
      else { d.dia = size(v.dia, 'Diameter'); d.len = size(v.len, 'Length'); }
      const deepest = shape === 'hcyl' ? d.dia : d.ht;
      const full = String(v.depth === undefined || v.depth === null ? '' : v.depth).trim() === '';
      d.depth = full ? deepest : L.num(v.depth, 'Water depth', { min: 0 }) * u.m;
      if (d.depth > deepest * (1 + 1e-9)) L.fail(`Water depth cannot be more than the tank's ${shape === 'hcyl' ? 'diameter' : 'height'}.`);
      d.depth = Math.min(d.depth, deepest);
      const flow = L.num(v.flow, 'Pump flow', { min: 0, max: 10000 });
      const vol = volumes(shape, d);
      const litres = vol.full * 1000, now = vol.now * 1000;
      if (litres < 1) L.fail('That tank holds less than 1 litre. Please check the sizes and unit.');
      const items = [
        { label: 'Capacity', value: L.fmt(litres, 0) + ' litres', highlight: true },
        { label: 'In gallons', value: `${L.fmt(litres / L_PER_UK_GAL, 0)} UK gallons (${L.fmt(litres / L_PER_US_GAL, 0)} US gallons)` },
        { label: 'In cubic feet and metres', value: `${L.fmt(litres / L_PER_CFT, 2)} cft (${L.fmt(vol.full, 3)} m³)` },
        { label: 'Water in the tank now', value: full ? 'Full (no depth given)' : `${L.fmt(now, 0)} litres (${L.fmt(now / litres * 100, 0)}% full)` },
        { label: 'Weight of water when full', value: L.fmt(litres, 0) + ' kg' }
      ];
      if (flow > 0) items.push({ label: full ? 'Time to fill from empty' : 'Time to fill to the top', value: hm((full ? litres : litres - now) / flow) });
      const rows = [0.25, 0.5, 0.75, 1].map(f => {
        const at = volumes(shape, Object.assign({}, d, { depth: deepest * f })).now * 1000;
        return [`${f * 100}% of the depth (${L.fmtSmart(deepest * f / u.m, 2)} ${v.units})`, L.fmt(at, 0)];
      });
      return {
        items,
        table: { caption: 'Litres at each water depth', columns: ['Water depth', 'Litres'], rows },
        note: 'Use the inside measurements. 1 litre of water weighs about 1 kg, so check that a roof or stand can carry the full tank. Gallons in Pakistan are usually UK (imperial) gallons of 4.546 litres.'
      };
    }
  };
  return { meta, spec, volumes, segment, hm };
});
