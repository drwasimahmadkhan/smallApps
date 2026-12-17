(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'road-trip-fuel-splitter', name: 'Road Trip Fuel Splitter', tagline: 'Share fuel cost among riders',
    features: ['Fuel used and its cost from distance, mileage and price', 'Riders who get off early pay only for the kilometres they rode', 'Each stretch of road is shared by the people in the car on it', 'Choose whether the driver pays a share', 'Tolls and parking split equally; shares rounded to whole rupees that add up exactly']
  };

  function blank(x) { return x === undefined || x === null || String(x).trim() === ''; }
  const rs = n => 'Rs ' + L.fmt(n, 0);

  /** Split `total` rupees into whole rupees in proportion to exact shares, so the parts add up to the rounded total. */
  function wholeRupees(shares) {
    const total = Math.round(L.sum(shares));
    const base = shares.map(s => Math.floor(s + 1e-9));
    let left = total - L.sum(base);
    const order = shares.map((s, i) => [s - base[i], i]).sort((a, b) => b[0] - a[0] || a[1] - b[1]);
    for (let k = 0; left > 0 && k < order.length; k++, left--) base[order[k][1]]++;
    return base;
  }

  /**
   * Everyone starts at the start; person i stays in the car for km[i]. Each stretch between drop-off
   * points costs perKm x length and is shared equally by the paying people still in the car.
   * payer[i] false = in the car but pays nothing (the driver, if chosen). A stretch with no payer is the driver's.
   */
  function fuelShares(km, payer, perKm, driverIndex) {
    const out = km.map(() => 0);
    const stops = [...new Set([0].concat(km))].sort((a, b) => a - b);
    for (let s = 1; s < stops.length; s++) {
      const a = stops[s - 1], b = stops[s], cost = (b - a) * perKm;
      const inCar = km.map((k, i) => k >= b ? i : -1).filter(i => i >= 0);
      const pay = inCar.filter(i => payer[i]);
      const who = pay.length ? pay : [driverIndex];
      who.forEach(i => { out[i] += cost / who.length; });
    }
    return out;
  }

  const spec = {
    inputs: [
      { id: 'distance', label: 'Trip distance (km, both ways for a return trip)', type: 'number', value: '600' },
      { id: 'mileage', label: 'Car mileage (km per litre)', type: 'number', value: '12' },
      { id: 'price', label: 'Fuel price per litre (Rs, example: use today\u2019s price)', type: 'number', value: '265' },
      { id: 'driver', label: 'Driver', type: 'text', value: 'Hamid' },
      { id: 'driverPays', label: 'Driver pays a share too', type: 'checkbox', value: true },
      { id: 'riders', label: 'Riders', type: 'rows', rowName: 'rider', columns: [
        { id: 'name', label: 'Rider', placeholder: 'Faraz' },
        { id: 'km', label: 'Km in the car (blank = whole trip)', type: 'number' }],
        value: [{ name: 'Faraz', km: '' }, { name: 'Usama', km: '300' }, { name: 'Kiran', km: '450' }] },
      { id: 'extras', label: 'Tolls and parking (Rs, split equally)', type: 'number', value: '2000' }
    ],
    compute(v) {
      const distance = L.num(v.distance, 'the trip distance', { positive: true, max: 20000 });
      const mileage = L.num(v.mileage, 'the mileage', { min: 1, max: 100 });
      const price = L.num(v.price, 'the fuel price', { min: 0, max: 10000 });
      const extras = L.num(blank(v.extras) ? '0' : v.extras, 'tolls and parking', { min: 0, max: 1e7 });
      const driverPays = v.driverPays === true || v.driverPays === 'true' || v.driverPays === 'on';
      const driver = String(v.driver || '').trim() || 'Driver';
      const rows = (v.riders || []).filter(r => !blank(r.name) || !blank(r.km));
      if (rows.length > 50) L.fail('Enter at most 50 riders.');
      const names = [driver], km = [distance], payer = [driverPays];
      rows.forEach((r, i) => {
        const name = String(r.name || '').trim() || `Rider ${i + 1}`;
        if (names.some(n => n.toLowerCase() === name.toLowerCase())) L.fail(`"${name}" is listed twice. Give each person a different name.`);
        const k = blank(r.km) ? distance : L.num(r.km, `km for ${name}`, { positive: true, max: 20000 });
        if (k > distance) L.fail(`${name} rode ${L.fmtSmart(k)} km, more than the ${L.fmtSmart(distance)} km trip.`);
        names.push(name); km.push(k); payer.push(true);
      });
      if (!rows.length && !driverPays) L.fail('Add at least one rider, or let the driver pay a share.');
      const litres = distance / mileage, fuel = litres * price, perKm = fuel / distance;
      const fuelPart = fuelShares(km, payer, perKm, 0);
      const payers = names.map((n, i) => i).filter(i => payer[i]);
      const extraPart = names.map((n, i) => payer[i] ? extras / payers.length : 0);
      const pays = wholeRupees(fuelPart.map((f, i) => f + extraPart[i]));
      const items = [
        { label: 'Fuel needed', value: `${L.fmt(litres, 1)} litres` },
        { label: 'Fuel cost', value: `${rs(fuel)} (Rs ${L.fmt(perKm, 2)} a km)` },
        { label: 'Total to share', value: rs(fuel + extras) + (extras ? ` incl. ${rs(extras)} tolls and parking` : '') }
      ];
      names.forEach((n, i) => { if (payer[i] || pays[i]) items.push({ label: n + (i === 0 ? ' (driver)' : ''), value: rs(pays[i]) + (i > 0 && km[i] < distance ? ` for ${L.fmtSmart(km[i])} km` : '') }); });
      return {
        items,
        bars: names.map((n, i) => ({ label: n, value: pays[i], display: rs(pays[i]) })),
        table: { caption: 'Who pays what', columns: ['Person', 'Km in the car', 'Fuel share', 'Tolls and parking', 'Pays'],
          rows: names.map((n, i) => [n + (i === 0 ? ' (driver)' : ''), L.fmtSmart(km[i], 1), L.fmt(fuelPart[i], 2), L.fmt(extraPart[i], 2), L.fmt(pays[i], 0)]) },
        note: 'Everyone is taken to start together; a rider with fewer km gets off along the way. Each stretch of road is split among the paying people in the car for that stretch. Shares are rounded to whole rupees and still add up to the total.'
      };
    }
  };
  return { meta, spec, fuelShares, wholeRupees };
});
