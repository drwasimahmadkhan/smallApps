(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'fuel-economy-converter', name: 'Fuel Economy Converter', tagline: 'km/l, l/100km and mpg',
    features: ['km per litre, litres per 100 km, US and UK miles per gallon', 'Fuel and cost for a trip in rupees', 'Handles the "lower is better" l/100km scale correctly', 'Refuses zero and impossible figures'] };

  const KM_PER_MILE = 1.609344, L_PER_US_GAL = 3.785411784, L_PER_UK_GAL = 4.54609;
  // Each unit as a function to and from km per litre (l/100km is inverse, so not a plain factor).
  const UNITS = {
    kmpl: { label: 'km per litre (km/l)', toKmpl: x => x, fromKmpl: k => k },
    l100: { label: 'litres per 100 km (l/100km)', toKmpl: x => 100 / x, fromKmpl: k => 100 / k },
    mpgus: { label: 'miles per US gallon (mpg US)', toKmpl: x => x * KM_PER_MILE / L_PER_US_GAL, fromKmpl: k => k * L_PER_US_GAL / KM_PER_MILE },
    mpguk: { label: 'miles per UK gallon (mpg UK)', toKmpl: x => x * KM_PER_MILE / L_PER_UK_GAL, fromKmpl: k => k * L_PER_UK_GAL / KM_PER_MILE }
  };

  /** Convert a fuel economy figure to every unit. */
  function convert(value, from) {
    const u = L.choice(UNITS, from, 'unit to convert from');
    const kmpl = u.toKmpl(value);
    const out = {};
    for (const id of Object.keys(UNITS)) out[id] = UNITS[id].fromKmpl(kmpl);
    return out;
  }

  const spec = {
    inputs: [
      { id: 'value', label: 'Fuel economy', type: 'number', value: '15' },
      { id: 'from', label: 'Unit', type: 'select', value: 'kmpl', options: Object.keys(UNITS).map(k => ({ value: k, label: UNITS[k].label })) },
      { id: 'distance', label: 'Trip distance (km, 0 to skip)', type: 'number', value: '370' },
      { id: 'price', label: 'Fuel price (Rs per litre, example; 0 to skip)', type: 'number', value: '265', help: 'Example only: type the price at your pump today.' }
    ],
    compute(v) {
      const x = L.num(v.value, 'Fuel economy', { positive: true, max: 10000 });
      const all = convert(x, v.from);
      if (all.kmpl < 0.01 || all.kmpl > 1000) L.fail('That figure works out beyond 0.01 to 1,000 km per litre. Please check the number and unit.');
      // A blank trip distance or price means "skip", like 0, as the labels say; text that is not a number is still refused.
      const orZero = x => (x === undefined || x === null || String(x).trim() === '' ? '0' : x);
      const dist = L.num(orZero(v.distance), 'Trip distance', { min: 0, max: 1000000 });
      const price = L.num(orZero(v.price), 'Fuel price', { min: 0, max: 100000 });
      const litres = dist / all.kmpl;
      const items = [
        { label: 'km per litre', value: L.fmt(all.kmpl, 2) + ' km/l', highlight: true },
        { label: 'Litres per 100 km', value: L.fmt(all.l100, 2) + ' l/100km' },
        { label: 'Miles per US gallon', value: L.fmt(all.mpgus, 2) + ' mpg' },
        { label: 'Miles per UK gallon', value: L.fmt(all.mpguk, 2) + ' mpg' }
      ];
      if (dist > 0) {
        items.push({ label: `Fuel for ${L.fmtSmart(dist, 1)} km`, value: L.fmt(litres, 2) + ' litres' });
        if (price > 0) items.push({ label: 'Trip fuel cost', value: 'Rs ' + L.fmt(litres * price, 0) });
        items.push({ label: 'Cost per km', value: price > 0 ? 'Rs ' + L.fmt(price / all.kmpl, 2) : '—' });
      }
      return {
        items,
        table: { caption: 'All units', columns: ['Unit', 'Value'], rows: Object.keys(UNITS).map(k => [UNITS[k].label, L.fmtSmart(all[k], 3)]) },
        note: 'For km/l and mpg higher is better; for l/100km lower is better. 1 mile = 1.609344 km, US gallon = 3.785 L, UK gallon = 4.546 L.'
      };
    }
  };
  return { meta, spec, convert, UNITS };
});
