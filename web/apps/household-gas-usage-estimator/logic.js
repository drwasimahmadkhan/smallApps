(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'household-gas-usage-estimator', name: 'Household Gas Usage Estimator', tagline: 'Monthly gas cost from usage',
    features: ['Estimate monthly gas use from your stove, geyser and heater hours', 'Or use your meter readings for the real usage',
      'Slab tariffs you enter (per MMBtu or per hm³), charged either all at one slab\'s rate or step by step', 'Fixed charges and sales tax added',
      'See which appliance uses the most gas'] };

  const MODES = { whole: 'All gas at the rate of the slab the total falls in', stepped: 'Each part at its own slab\'s rate (stepped)' };
  const UNITS = { mmbtu: 'Rs per MMBtu', hm3: 'Rs per hm³ (100 cubic metres)' };
  const blank = x => x === undefined || x === null || String(x).trim() === '';

  /** "0.25: 200" lines -> [{ upto (hm³, Infinity for the last), rate }] in rising order. */
  function parseSlabs(text) {
    const out = [];
    L.lines(text).map(s => s.trim()).filter(Boolean).forEach((line, i) => {
      const m = /^(.+?)\s*[:=]\s*(.+)$/.exec(line);
      if (!m) L.fail(`Slab line ${i + 1} should look like "0.5: 300" (up to 0.5 hm³ a month, rate 300) or "above: 3500".`);
      const upto = /^(above|more|over|rest|\*)$/i.test(m[1]) ? Infinity : L.num(m[1], `slab line ${i + 1} limit (hm³)`, { positive: true, max: 1000 });
      const rate = L.num(m[2], `slab line ${i + 1} rate`, { min: 0, max: 1e6 });
      if (out.length && !(upto > out[out.length - 1].upto)) L.fail(`Slab line ${i + 1}: limits must rise from one line to the next.`);
      out.push({ upto, rate });
    });
    if (!out.length) L.fail('Enter at least one tariff slab, like "above: 1500".');
    if (out.length > 20) L.fail('Enter at most 20 slabs.');
    return out;
  }

  /** Charge for hm³ of gas; perUnit converts one hm³ into the rate's unit (MMBtu per hm³, or 1). */
  function slabCharge(hm3, slabs, mode, perUnit) {
    const top = slabs[slabs.length - 1];
    if (top.upto !== Infinity && hm3 > top.upto + 1e-12) L.fail(`Usage of ${L.fmtSmart(hm3, 3)} hm³ is above your last slab (${top.upto} hm³). Add a last line like "above: 3500".`);
    const idx = slabs.findIndex(s => hm3 <= s.upto + 1e-12);
    if (mode === 'whole') return { charge: hm3 * perUnit * slabs[idx].rate, slab: idx, parts: [{ hm3, rate: slabs[idx].rate }] };
    let prev = 0, charge = 0;
    const parts = [];
    for (let i = 0; i <= idx; i++) {
      const q = Math.min(hm3, slabs[i].upto) - prev;
      if (q > 0) { charge += q * perUnit * slabs[i].rate; parts.push({ hm3: q, rate: slabs[i].rate }); }
      prev = slabs[i].upto;
    }
    return { charge, slab: idx, parts };
  }

  const spec = {
    inputs: [
      { id: 'apps', label: 'Gas appliances', type: 'rows', rowName: 'appliance', columns: [
        { id: 'name', label: 'Appliance' }, { id: 'rate', label: 'Gas use (m³ per hour)', type: 'number' }, { id: 'hours', label: 'Hours per day', type: 'number' }],
        value: [{ name: 'Cooking stove', rate: '0.3', hours: '3' }, { name: 'Geyser', rate: '1', hours: '1' }, { name: 'Room heater', rate: '0.25', hours: '4' }] },
      { id: 'days', label: 'Days in the billing month', type: 'number', value: '30' },
      { id: 'prev', label: 'Meter: previous reading in m³ (optional)', type: 'number', value: '', help: 'Fill both readings to price your real usage instead of the appliance estimate.' },
      { id: 'curr', label: 'Meter: current reading in m³ (optional)', type: 'number', value: '' },
      { id: 'slabs', label: 'Tariff slabs: up to hm³ per month: rate (example figures, use your own)', type: 'textarea', rows: 7,
        value: '0.25: 200\n0.5: 300\n1: 600\n2: 1200\n3: 1800\n4: 2500\nabove: 3500', help: '1 hm³ = 100 m³. Copy the slab rates from your bill or the latest OGRA notice; the defaults are only an example.' },
      { id: 'unit', label: 'Slab rates are in', type: 'select', value: 'mmbtu', options: Object.keys(UNITS).map(k => ({ value: k, label: UNITS[k] })) },
      { id: 'heat', label: 'MMBtu in one hm³ (heat value, example 3.5)', type: 'number', value: '3.5', help: 'Used only when rates are per MMBtu. Your gas company states it; it is usually 3.3 to 3.7.' },
      { id: 'mode', label: 'How slabs are charged', type: 'select', value: 'whole', options: Object.keys(MODES).map(k => ({ value: k, label: MODES[k] })) },
      { id: 'fixed', label: 'Fixed charges per month (meter rent etc., Rs)', type: 'number', value: '40' },
      { id: 'tax', label: 'Sales tax % (example 18)', type: 'number', value: '18' }
    ],
    compute(v) {
      const days = L.num(v.days, 'Days in the billing month', { integer: true, min: 1, max: 62 });
      const apps = (v.apps || []).filter(a => !['name', 'rate', 'hours'].every(k => blank(a[k]))).map((a, i) => {
        const n = String(a.name || '').trim() || `Appliance ${i + 1}`;
        const rate = L.num(a.rate, `${n} gas use`, { min: 0, max: 20 });
        const hours = L.num(a.hours, `${n} hours per day`, { min: 0, max: 24 });
        return { name: n, m3: rate * hours * days };
      });
      if (apps.length > 50) L.fail('Enter at most 50 appliances.');
      const est = apps.reduce((a, x) => a + x.m3, 0);
      let used = est, source = 'appliance estimate';
      if (!blank(v.prev) || !blank(v.curr)) {
        if (blank(v.prev) || blank(v.curr)) L.fail('Fill both meter readings, or clear both to use the appliance estimate.');
        const prev = L.num(v.prev, 'the previous reading', { min: 0, max: 1e8 });
        const curr = L.num(v.curr, 'the current reading', { min: 0, max: 1e8 });
        if (curr < prev) L.fail('The current meter reading is lower than the previous one. Check both (or the meter was replaced).');
        if (curr - prev > 100000) L.fail('More than 100,000 m³ in a month is not household use: check the readings.');
        used = curr - prev; source = 'meter readings';
      } else if (!apps.length) L.fail('Add your gas appliances, or fill both meter readings.');
      const slabs = parseSlabs(v.slabs);
      L.choice(UNITS, v.unit, 'rate unit');
      L.choice(MODES, v.mode, 'slab method');
      const heat = v.unit === 'mmbtu' ? L.num(v.heat, 'MMBtu in one hm³', { positive: true, max: 10 }) : 1;
      const fixed = L.num(v.fixed, 'Fixed charges', { min: 0, max: 1e6 });
      const tax = L.num(v.tax, 'Sales tax %', { min: 0, max: 100 });
      const hm3 = used / 100;
      const c = slabCharge(hm3, slabs, v.mode, heat);
      const taxAmt = (c.charge + fixed) * tax / 100;
      const total = c.charge + fixed + taxAmt;
      const slab = slabs[c.slab];
      const prevLimit = c.slab ? slabs[c.slab - 1].upto : 0;
      const rs = x => 'Rs ' + L.fmtLakh(x, 2);
      const items = [
        { label: 'Estimated bill for the month', value: rs(total), highlight: true },
        { label: `Gas used (${source})`, value: `${L.fmtSmart(used, 2)} m³ = ${L.fmtSmart(hm3, 4)} hm³` + (v.unit === 'mmbtu' ? ` = ${L.fmtSmart(hm3 * heat, 3)} MMBtu` : '') },
        { label: 'Slab', value: `${slab.upto === Infinity ? `above ${prevLimit}` : `${prevLimit} to ${slab.upto}`} hm³ at Rs ${L.fmtSmart(slab.rate, 2)} ${v.unit === 'mmbtu' ? 'per MMBtu' : 'per hm³'}` },
        { label: 'Gas charge', value: rs(c.charge) },
        { label: 'Fixed charges + tax', value: `${rs(fixed)} + ${rs(taxAmt)}` },
        { label: 'Average per day', value: rs(total / days) }
      ];
      if (source === 'meter readings' && apps.length) items.push({ label: 'Your appliance estimate', value: `${L.fmtSmart(est, 2)} m³ (${est > used ? 'more' : 'less'} than the meter by ${L.fmtSmart(Math.abs(est - used), 2)} m³)` });
      if (slab.upto !== Infinity && c.slab < slabs.length - 1) {
        const room = (slab.upto - hm3) * 100;
        items.push({ label: 'Room before the next slab', value: `${L.fmtSmart(room, 2)} m³ more this month` });
      }
      return {
        items,
        table: apps.length ? { caption: `Appliances over ${days} days (estimate)`, columns: ['Appliance', 'm³ a month', 'Share', 'Share of gas charge'],
          rows: apps.slice().sort((a, b) => b.m3 - a.m3).map(a => [a.name, L.fmtSmart(a.m3, 2), est ? L.pct(a.m3 / est * 100, 1) : '—', est ? rs(c.charge * a.m3 / est) : '—']) } : undefined,
        bars: apps.length && est ? apps.map(a => ({ label: a.name, value: a.m3, display: L.fmtSmart(a.m3, 1) + ' m³' })) : undefined,
        note: 'Tariff figures are examples, not current rates: gas prices change often. Appliance gas use varies; the rating plate or manual gives it (1 m³ per hour is about 35,000 BTU per hour or 10 kW).'
      };
    }
  };
  return { meta, spec, parseSlabs, slabCharge };
});
