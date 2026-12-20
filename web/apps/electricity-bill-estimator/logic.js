(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'electricity-bill-estimator', name: 'Electricity Bill Estimator', tagline: 'Monthly bill from units with slab-based tariff',
    features: ['Your own slab rates (copy them from your bill or the tariff notice)', 'Two slab methods: each block at its own rate, or all units at the rate of the slab reached',
      'Fuel price adjustment, fixed charge, electricity duty and sales tax', 'Slab-by-slab breakdown and average cost per unit'] };

  /** Strict decimal: digits with optional thousands commas and one decimal point (no 0x, no "1,5"). */
  function strictNum(value, label, opts) {
    const s = String(value === undefined || value === null ? '' : value).trim();
    if (s !== '' && !/^[+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?$|^[+-]?\.\d+$/.test(s)) L.fail(`Enter a plain number for ${label} (like 1250 or 1,250.5).`);
    return L.num(s, label, opts);
  }

  /** rows [{upto, rate}] -> [{from, to (Infinity for the open last slab), rate}] checked for order. */
  function parseSlabs(rows) {
    const used = (rows || []).filter(r => String(r.upto === undefined ? '' : r.upto).trim() !== '' || String(r.rate === undefined ? '' : r.rate).trim() !== '');
    if (!used.length) L.fail('Add at least one tariff slab.');
    if (used.length > 20) L.fail('Use at most 20 slabs.');
    let prev = 0;
    return used.map((r, i) => {
      const rate = strictNum(r.rate, `Slab ${i + 1} rate`, { min: 0, max: 1000 });
      const open = String(r.upto === undefined ? '' : r.upto).trim() === '';
      if (open && i !== used.length - 1) L.fail(`Slab ${i + 1}: only the last slab can have a blank "up to" (meaning "and above").`);
      const to = open ? Infinity : strictNum(r.upto, `Slab ${i + 1} "up to" units`, { min: 1, max: 1e6 });
      if (to <= prev) L.fail(`Slab ${i + 1}: "up to" must be more than the slab before (${prev}).`);
      const s = { from: prev, to, rate };
      prev = to;
      return s;
    });
  }

  /**
   * Energy charge for `units`.
   * stepped: each block of units at its own rate (100 at the first rate, the next 100 at the second...).
   * single: every unit at the rate of the slab the total falls in.
   */
  function energyCharge(units, slabs, method) {
    const last = slabs[slabs.length - 1];
    if (units > last.to) L.fail(`${L.fmtSmart(units)} units is above your last slab (${L.fmtSmart(last.to)}). Leave the last "up to" blank to cover any higher use.`);
    if (method === 'single') {
      const s = slabs.find(x => units <= x.to);
      return { total: units * s.rate, lines: [{ slab: s, units, amount: units * s.rate }] };
    }
    if (method !== 'stepped') L.fail('Choose how the slabs are applied.');
    const lines = [];
    for (const s of slabs) {
      const inSlab = Math.min(units, s.to) - s.from;
      if (inSlab <= 0) break;
      lines.push({ slab: s, units: inSlab, amount: inSlab * s.rate });
    }
    return { total: L.sum(lines.map(l => l.amount)), lines };
  }

  function slabName(s) { return s.to === Infinity ? `Above ${L.fmtSmart(s.from)}` : `${L.fmtSmart(s.from + 1)}–${L.fmtSmart(s.to)}`; }

  function bill(o) {
    const slabs = parseSlabs(o.slabs);
    const e = energyCharge(o.units, slabs, o.method);
    const fpa = o.units * o.fpa;
    const duty = (e.total + fpa) * o.duty / 100;
    const beforeTax = e.total + fpa + o.fixed + duty;
    if (beforeTax < 0) L.fail('The fuel adjustment makes the charges negative. Check the adjustment per unit.');
    const tax = beforeTax * o.gst / 100;
    const total = beforeTax + tax + o.other;
    return { energy: e.total, lines: e.lines, fpa, duty, tax, fixed: o.fixed, other: o.other, total };
  }

  const rs = n => 'Rs ' + L.fmt(n, 2);
  const spec = {
    inputs: [
      { id: 'units', label: 'Units used this month (kWh)', type: 'number', value: '250', help: 'Current reading minus previous reading on your bill.' },
      { id: 'slabs', label: 'Tariff slabs (example rates: copy yours from your bill or the latest tariff notice)', type: 'rows', rowName: 'slab',
        columns: [{ id: 'upto', label: 'Up to units (blank = and above)', type: 'number' }, { id: 'rate', label: 'Rate (Rs per unit)', type: 'number' }],
        value: [{ upto: '100', rate: '22' }, { upto: '200', rate: '28' }, { upto: '300', rate: '33' }, { upto: '400', rate: '38' }, { upto: '500', rate: '41' }, { upto: '700', rate: '45' }, { upto: '', rate: '50' }] },
      { id: 'method', label: 'How slabs are applied', type: 'select', value: 'stepped', options: [
        { value: 'stepped', label: 'Each block at its own rate (slab benefit)' }, { value: 'single', label: 'All units at the rate of the slab reached' }] },
      { id: 'fpa', label: 'Fuel / price adjustment (Rs per unit, can be negative)', type: 'number', value: '0' },
      { id: 'fixed', label: 'Fixed charge (Rs per month)', type: 'number', value: '0' },
      { id: 'duty', label: 'Electricity duty (% of energy and adjustment, example)', type: 'number', value: '1.5' },
      { id: 'gst', label: 'Sales tax (% of all charges above, example)', type: 'number', value: '18' },
      { id: 'other', label: 'Other fees not taxed (Rs)', type: 'number', value: '0' }
    ],
    compute(v) {
      const units = strictNum(v.units, 'Units used', { min: 0, max: 1000000 });
      const b = bill({ units, slabs: v.slabs, method: v.method || 'stepped',
        fpa: strictNum(v.fpa, 'Fuel adjustment', { min: -100, max: 100 }), fixed: strictNum(v.fixed, 'Fixed charge', { min: 0, max: 1e7 }),
        duty: strictNum(v.duty, 'Electricity duty', { min: 0, max: 100 }), gst: strictNum(v.gst, 'Sales tax', { min: 0, max: 100 }),
        other: strictNum(v.other, 'Other fees', { min: 0, max: 1e7 }) });
      return {
        items: [
          { label: 'Estimated bill', value: rs(b.total) },
          { label: 'Energy charge', value: rs(b.energy) },
          { label: 'Fuel / price adjustment', value: rs(b.fpa) },
          { label: 'Fixed charge', value: rs(b.fixed) },
          { label: 'Electricity duty', value: rs(b.duty) },
          { label: 'Sales tax', value: rs(b.tax) },
          { label: 'Other fees', value: rs(b.other) },
          { label: 'Average cost per unit', value: units > 0 ? rs(b.total / units) : '— (no units used)' }
        ],
        table: { caption: v.method === 'single' ? 'All units are charged at one slab rate' : 'Energy charge by slab',
          columns: ['Slab (units)', 'Units charged', 'Rate (Rs/unit)', 'Amount (Rs)'],
          rows: b.lines.map(l => [slabName(l.slab), L.fmtSmart(l.units, 2), L.fmtSmart(l.slab.rate, 2), L.fmt(l.amount, 2)]) },
        note: 'An estimate. Rates, adjustments and taxes change often and differ by company and consumer type, so check them against your latest bill. Some bills also add arrears, surcharges or late-payment fees.'
      };
    }
  };
  return { meta, spec, parseSlabs, energyCharge, bill };
});
