(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'air-conditioner-size-calculator', name: 'Air Conditioner Size Calculator', tagline: 'AC tonnage by room size',
    features: ['Tons and BTU/h from room length, width and ceiling height', 'Allows for Pakistani summer heat, sun and a roof overhead', 'Extra people and kitchens', 'Nearest standard AC size to buy'] };

  // Rule-of-thumb cooling per square foot of floor (10 ft ceiling, normal sun). The very hot figure follows
  // common Pakistani dealer guidance (a 1 ton unit for about 150-200 sq ft in a 40-48 °C summer).
  const CLIMATE = { veryhot: { label: 'Very hot summer (Lahore, Multan, Karachi inland: 40-48 °C)', btu: 60 }, hot: { label: 'Hot (35-40 °C)', btu: 45 }, mild: { label: 'Mild (hill areas, under 35 °C)', btu: 30 } };
  const EXPOSURE = { shaded: { label: 'Shaded, rooms above and around', f: 0.9 }, normal: { label: 'Normal', f: 1 }, sunny: { label: 'Walls in strong sun (west or south facing)', f: 1.15 }, roof: { label: 'Top floor, roof above in the sun', f: 1.25 } };
  const SIZES = [1, 1.5, 2, 2.5, 3, 4];
  const BTU_PER_TON = 12000, KW_PER_BTU = 0.00029307107;

  /** Heat load in BTU/h with each part listed. */
  function load(lengthFt, widthFt, heightFt, climate, exposure, people, kitchen) {
    const area = lengthFt * widthFt;
    const base = area * L.choice(CLIMATE, climate, 'climate').btu;
    const hf = Math.max(0.8, heightFt / 10);
    const height = base * (hf - 1);
    const sun = (base + height) * (L.choice(EXPOSURE, exposure, 'sun exposure').f - 1);
    const extraPeople = Math.max(0, people - 2) * 600;
    const cook = kitchen ? 4000 : 0;
    return { area, base, height, sun, extraPeople, cook, total: base + height + sun + extraPeople + cook };
  }
  /** Smallest standard size that covers the load, or several 2 ton units for very large rooms. */
  function pick(tons) {
    const one = SIZES.find(s => s >= tons - 1e-9);
    if (one !== undefined) return { count: 1, size: one };
    return { count: Math.ceil(tons / 2 - 1e-9), size: 2 };
  }
  const tonText = t => L.fmtSmart(t, 1) + ' ton';

  const spec = {
    inputs: [
      { id: 'len', label: 'Room length (ft)', type: 'number', value: '14' },
      { id: 'wid', label: 'Room width (ft)', type: 'number', value: '12' },
      { id: 'ht', label: 'Ceiling height (ft)', type: 'number', value: '10' },
      { id: 'climate', label: 'Climate', type: 'select', value: 'veryhot', options: Object.keys(CLIMATE).map(k => ({ value: k, label: CLIMATE[k].label })) },
      { id: 'exposure', label: 'Sun and roof', type: 'select', value: 'normal', options: Object.keys(EXPOSURE).map(k => ({ value: k, label: EXPOSURE[k].label })) },
      { id: 'people', label: 'People usually in the room', type: 'number', value: '2' },
      { id: 'kitchen', label: 'This is a kitchen', type: 'checkbox', value: false }
    ],
    compute(v) {
      const len = L.num(v.len, 'Room length', { positive: true, max: 200 }), wid = L.num(v.wid, 'Room width', { positive: true, max: 200 });
      const ht = L.num(v.ht, 'Ceiling height', { min: 6, max: 30 });
      const people = L.num(v.people, 'People', { integer: true, min: 0, max: 200 });
      const kitchen = v.kitchen === true || v.kitchen === 'true' || v.kitchen === 'on';
      const r = load(len, wid, ht, v.climate, v.exposure, people, kitchen);
      if (r.area < 20) L.fail('The room must be at least 20 sq ft. Please check the length and width.');
      const tons = r.total / BTU_PER_TON, p = pick(tons);
      const rows = [['Room floor', L.fmt(r.base, 0)]];
      if (r.height) rows.push([`Ceiling ${ht > 10 ? 'above' : 'below'} 10 ft`, L.fmt(r.height, 0)]);
      if (r.sun) rows.push(['Sun and roof', L.fmt(r.sun, 0)]);
      if (r.extraPeople) rows.push([`${people - 2} extra ${people - 2 === 1 ? 'person' : 'people'}`, L.fmt(r.extraPeople, 0)]);
      if (r.cook) rows.push(['Kitchen', L.fmt(r.cook, 0)]);
      rows.push(['Total', L.fmt(r.total, 0)]);
      return {
        items: [
          { label: 'Recommended AC', value: p.count === 1 ? tonText(p.size) : `${p.count} units of ${tonText(p.size)} (too big for one unit)`, highlight: true },
          { label: 'Cooling needed', value: L.fmt(tons, 2) + ' ton' },
          { label: 'Heat load', value: L.fmt(r.total, 0) + ' BTU/h' },
          { label: 'Cooling in kW', value: L.fmt(r.total * KW_PER_BTU, 2) + ' kW' },
          { label: 'Floor area', value: L.fmt(r.area, 0) + ' sq ft' }
        ],
        table: { caption: 'Heat load (BTU/h)', columns: ['Part', 'BTU/h'], rows },
        note: '1 ton = 12,000 BTU/h = 3.52 kW. A rule-of-thumb estimate, not a full heat-load survey: big windows, poor insulation or many appliances need more. Inverter ACs lose some capacity above 46 °C, so in doubt choose the next size up.'
      };
    }
  };
  return { meta, spec, load, pick };
});
