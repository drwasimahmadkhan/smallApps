(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'electricity-cost-of-appliance', name: 'Electricity Cost of Appliance', tagline: 'Running cost per appliance',
    features: ['List appliances with watts, how many and hours a day', 'Units (kWh) and rupees per day, month and year for each', 'Which appliance costs the most', 'Your own rate per unit, so it fits any tariff'] };

  /** Read the appliance rows; fully blank rows are skipped. */
  function readRows(rows) {
    const blank = x => x === undefined || x === null || String(x).trim() === '';
    const out = [];
    (Array.isArray(rows) ? rows : []).forEach((r, i) => {
      if (blank(r.name) && blank(r.watts) && blank(r.qty) && blank(r.hours)) return;
      const n = `row ${i + 1}`;
      const watts = L.num(r.watts, `Watts in ${n}`, { min: 0, max: 100000 });
      const qty = L.num(blank(r.qty) ? '1' : r.qty, `How many in ${n}`, { integer: true, min: 0, max: 1000 });
      const hours = L.num(r.hours, `Hours a day in ${n}`, { min: 0, max: 24 });
      out.push({ name: String(r.name || '').trim() || `Appliance ${i + 1}`, watts, qty, hours, kwhDay: watts * qty * hours / 1000 });
    });
    if (out.length > 100) L.fail('Use at most 100 appliances.');
    return out;
  }

  /** Units and cost for each appliance and in total. */
  function costs(items, days, rate) {
    const rows = items.map(a => ({ ...a, kwhMonth: a.kwhDay * days, costMonth: a.kwhDay * days * rate }));
    const kwhDay = L.sum(rows.map(r => r.kwhDay));
    return { rows, kwhDay, kwhMonth: kwhDay * days, costDay: kwhDay * rate, costMonth: kwhDay * days * rate, costYear: kwhDay * 365 * rate };
  }

  const rs = x => 'Rs ' + L.fmt(x, x < 100 ? 2 : 0);
  const spec = {
    inputs: [
      { id: 'items', label: 'Appliances', type: 'rows', rowName: 'appliance', wide: true, columns: [
        { id: 'name', label: 'Appliance', placeholder: 'Fan' }, { id: 'watts', label: 'Watts each', type: 'number' },
        { id: 'qty', label: 'How many', type: 'number', value: '1' }, { id: 'hours', label: 'Hours a day', type: 'number' }],
        value: [{ name: 'Ceiling fan', watts: '80', qty: '3', hours: '12' }, { name: '1.5 ton inverter AC (average draw)', watts: '1100', qty: '1', hours: '8' },
          { name: 'Fridge (average draw)', watts: '100', qty: '1', hours: '24' }, { name: 'LED bulb', watts: '12', qty: '6', hours: '6' }, { name: 'Iron', watts: '1000', qty: '1', hours: '0.5' }] },
      { id: 'rate', label: 'Cost per unit (Rs per kWh, example)', type: 'number', value: '60', help: 'Example only. For your real rate, divide your last bill total by the units used.' },
      { id: 'days', label: 'Days in the month', type: 'number', value: '30' }
    ],
    compute(v) {
      const items = readRows(v.items);
      if (!items.length) L.fail('Add at least one appliance with its watts and hours.');
      const rate = L.num(v.rate, 'Cost per unit', { min: 0, max: 1000 });
      const days = L.num(v.days, 'Days in the month', { integer: true, min: 1, max: 31 });
      const c = costs(items, days, rate);
      if (c.kwhDay <= 0) L.fail('These appliances use no electricity. Enter watts and hours.');
      const top = c.rows.slice().sort((a, b) => b.kwhDay - a.kwhDay)[0];
      return {
        items: [
          { label: 'Cost per month', value: rs(c.costMonth), highlight: true },
          { label: 'Units per month', value: L.fmt(c.kwhMonth, 1) + ' kWh' },
          { label: 'Cost per day', value: `${rs(c.costDay)} (${L.fmt(c.kwhDay, 2)} kWh)` },
          { label: 'Cost per year', value: rs(c.costYear) },
          { label: 'Costs the most', value: `${top.name}: ${rs(top.costMonth)} a month (${L.fmt(top.kwhDay / c.kwhDay * 100, 0)}%)` }
        ],
        table: { caption: `Each appliance over ${days} days`, columns: ['Appliance', 'Watts', 'Hours a day', 'Units (kWh)', 'Cost (Rs)'],
          rows: c.rows.map(r => [r.name + (r.qty !== 1 ? ` × ${r.qty}` : ''), L.fmtSmart(r.watts), L.fmtSmart(r.hours, 2), L.fmt(r.kwhMonth, 1), L.fmt(r.costMonth, 0)]) },
        bars: c.rows.map(r => ({ label: r.name, value: r.costMonth, display: rs(r.costMonth) })),
        note: '1 unit = 1 kWh = 1,000 watts for 1 hour. ACs and fridges cycle on and off, so use their average draw, not the label maximum (an inverter AC often averages half to two thirds of its rating). Slab tariffs, taxes and fixed charges change the real rate per unit.'
      };
    }
  };
  return { meta, spec, readRows, costs };
});
