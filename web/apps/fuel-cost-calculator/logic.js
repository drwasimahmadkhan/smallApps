(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'fuel-cost-calculator', name: 'Fuel Cost Calculator', tagline: 'Trip fuel cost from distance, mileage and fuel price',
    features: ['Mileage in km per litre or litres per 100 km', 'Round trip option', 'Cost per person and per km', 'Shows the average in the other unit too'] };
  // L.num also reads 0x/0b forms ("0x10" is 16); only plain decimal numbers are accepted here.
  function num(value, label, opts) {
    const s = String(value === undefined || value === null ? '' : value).trim().replace(/,/g, '');
    if (s !== '' && !/^[+-]?(\d+\.?\d*|\.\d+)(e[+-]?\d+)?$/i.test(s)) L.fail(`Enter a valid number for ${label}.`);
    return L.num(value, label, opts);
  }
  function cost(km, mileage, unit, price, roundTrip, people) {
    const dist = km * (roundTrip ? 2 : 1);
    const litres = unit === 'l100' ? dist * mileage / 100 : dist / mileage;
    const total = litres * price;
    return { dist, litres, total, each: total / people, perKm: total / dist };
  }
  const spec = {
    inputs: [
      { id: 'km', label: 'Distance (km, one way)', type: 'number', value: '380' },
      { id: 'mileage', label: 'Fuel average', type: 'number', value: '12' },
      { id: 'unit', label: 'Average is in', type: 'select', value: 'kml', options: [{ value: 'kml', label: 'km per litre' }, { value: 'l100', label: 'litres per 100 km' }] },
      { id: 'price', label: 'Fuel price per litre', type: 'number', value: '265' },
      { id: 'round', label: 'Round trip (there and back)', type: 'checkbox', value: true },
      { id: 'people', label: 'Share between people', type: 'number', value: '1' }
    ],
    compute(v) {
      if (v.unit !== 'kml' && v.unit !== 'l100') L.fail('Choose how the fuel average is given.');
      const mileage = num(v.mileage, 'Fuel average', { positive: true, max: 1000 });
      const r = cost(num(v.km, 'Distance', { positive: true, max: 1e7 }), mileage, v.unit,
        num(v.price, 'Fuel price', { positive: true, max: 1e6 }), v.round, num(String(v.people === undefined ? '' : v.people).trim() || '1', 'People', { integer: true, min: 1, max: 100 }));
      // 100 / x converts both ways between km per litre and litres per 100 km.
      const other = v.unit === 'kml' ? L.fmt(100 / mileage, 1) + ' litres per 100 km' : L.fmt(100 / mileage, 1) + ' km per litre';
      return { items: [{ label: 'Fuel cost', value: L.fmt(r.total) }, { label: 'Fuel needed', value: L.fmt(r.litres, r.litres < 1 ? 2 : 1) + ' litres' },
        { label: 'Total distance', value: L.fmt(r.dist, r.dist < 10 ? 1 : 0) + ' km' }, { label: 'Per person', value: L.fmt(r.each) }, { label: 'Cost per km', value: L.fmt(r.perKm) },
        { label: 'Same average as', value: other }] };
    }
  };
  return { meta, spec, cost };
});
