(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'mileage-log-calculator', name: 'Mileage Log Calculator', tagline: 'Fuel efficiency over fill-ups',
    features: ['Log each fill-up: date, odometer, fuel and amount paid', 'Full-tank to full-tank method: half fills are added to the next full tank, so the average stays right',
      'Km per litre, litres per 100 km or miles per gallon (US or UK)', 'Cost per km and fuel spend per 30 days', 'Best and worst stretch, and the price paid per litre at each fill'] };

  const DIST = { km: { label: 'Kilometres', short: 'km', toKm: 1 }, mi: { label: 'Miles', short: 'mi', toKm: 1.609344 } };
  const VOL = { l: { label: 'Litres', short: 'L', toL: 1 }, usgal: { label: 'US gallons', short: 'US gal', toL: 3.785411784 }, ukgal: { label: 'UK gallons', short: 'UK gal', toL: 4.54609 } };
  const MAX_ROWS = 500;
  const blankRow = r => ['date', 'odo', 'fuel', 'amount'].every(k => String(r[k] === undefined || r[k] === null ? '' : r[k]).trim() === '');
  const blank = x => x === undefined || x === null || String(x).trim() === '';

  function readRows(rows) {
    const list = (rows || []).map((r, i) => ({ r, i })).filter(x => !blankRow(x.r));
    if (list.length > MAX_ROWS) L.fail(`Enter at most ${MAX_ROWS} fill-ups.`);
    const fills = list.map(({ r, i }) => {
      const n = `Row ${i + 1}`;
      const full = L.choice({ yes: true, no: false }, String(r.full === undefined ? 'yes' : r.full), `${n} full tank (yes or no)`);
      return {
        row: i + 1,
        date: L.parseDate(r.date, `${n} date`, { minYear: 1950, maxYear: 2100 }),
        odo: L.num(r.odo, `${n} odometer`, { min: 0, max: 1e7 }),
        fuel: L.num(r.fuel, `${n} fuel`, { positive: true, max: 2000 }),
        amount: blank(r.amount) ? null : L.num(r.amount, `${n} amount paid`, { min: 0, max: 1e8 }),
        full
      };
    });
    if (fills.length < 2) L.fail('Add at least two fill-ups. Fill the tank to full each time if you can.');
    fills.sort((a, b) => a.odo - b.odo);
    for (let k = 1; k < fills.length; k++) {
      if (fills[k].odo === fills[k - 1].odo) L.fail(`Rows ${fills[k - 1].row} and ${fills[k].row} have the same odometer reading.`);
      if (fills[k].date < fills[k - 1].date) L.fail(`Row ${fills[k].row} has a higher odometer than row ${fills[k - 1].row} but an earlier date. Check both.`);
    }
    return fills;
  }

  /** Stretches from one full tank to the next; half fills in between count toward the stretch they end in. */
  function stretches(fills) {
    const out = [];
    let anchor = null, fuel = 0, money = 0, priced = true;
    for (const f of fills) {
      if (anchor) { fuel += f.fuel; if (f.amount === null) priced = false; else money += f.amount; }
      if (f.full) {
        if (anchor) out.push({ from: anchor, to: f, dist: f.odo - anchor.odo, fuel, money: priced ? money : null });
        anchor = f; fuel = 0; money = 0; priced = true;
      }
    }
    return out;
  }

  const spec = {
    inputs: [
      { id: 'fills', label: 'Fill-ups', type: 'rows', rowName: 'fill-up', columns: [
        { id: 'date', label: 'Date', type: 'date' }, { id: 'odo', label: 'Odometer', type: 'number' }, { id: 'fuel', label: 'Fuel added', type: 'number' },
        { id: 'amount', label: 'Amount paid', type: 'number' }, { id: 'full', label: 'Filled to full?', type: 'select', value: 'yes', options: [{ value: 'yes', label: 'Yes' }, { value: 'no', label: 'No, part fill' }] }],
        value: [
          { date: '2026-11-01', odo: '10000', fuel: '30', amount: '8400', full: 'yes' },
          { date: '2026-11-10', odo: '10360', fuel: '30', amount: '8700', full: 'yes' },
          { date: '2026-11-20', odo: '10600', fuel: '15', amount: '4500', full: 'no' },
          { date: '2026-11-28', odo: '10900', fuel: '25', amount: '7250', full: 'yes' }] },
      { id: 'dist', label: 'Odometer in', type: 'select', value: 'km', options: Object.keys(DIST).map(k => ({ value: k, label: DIST[k].label })) },
      { id: 'vol', label: 'Fuel in', type: 'select', value: 'l', options: Object.keys(VOL).map(k => ({ value: k, label: VOL[k].label })) },
      { id: 'cur', label: 'Currency', type: 'text', value: 'Rs' }
    ],
    compute(v) {
      const du = L.choice(DIST, v.dist, 'distance unit');
      const vu = L.choice(VOL, v.vol, 'fuel unit');
      const cur = String(v.cur || '').trim().slice(0, 6);
      const money = x => (cur ? cur + ' ' : '') + L.fmt(x, 2);
      const fills = readRows(v.fills);
      const st = stretches(fills);
      const eff = (d, f) => d / f;                               // user units, e.g. km per litre
      const per100 = (d, f) => (f * vu.toL) / (d * du.toKm) * 100; // litres per 100 km
      const effLabel = `${du.short} per ${vu.short === 'L' ? 'litre' : vu.short}`;
      const totalSpent = fills.reduce((a, f) => a + (f.amount || 0), 0);
      const items = [];
      if (!st.length) {
        items.push({ label: 'Average', value: 'needs two full-tank fill-ups: mark when you filled to full', highlight: true });
      } else {
        const D = st.reduce((a, s) => a + s.dist, 0), F = st.reduce((a, s) => a + s.fuel, 0);
        const best = st.reduce((a, s) => (eff(s.dist, s.fuel) > eff(a.dist, a.fuel) ? s : a));
        const worst = st.reduce((a, s) => (eff(s.dist, s.fuel) < eff(a.dist, a.fuel) ? s : a));
        items.push({ label: 'Average', value: `${L.fmt(eff(D, F), 2)} ${effLabel}`, highlight: true });
        items.push({ label: 'Litres per 100 km', value: L.fmt(per100(D, F), 2) });
        items.push({ label: 'Distance measured', value: `${L.fmt(D, 0)} ${du.short} on ${L.fmtSmart(F, 2)} ${vu.short}` });
        if (st.every(s => s.money !== null)) {
          const M = st.reduce((a, s) => a + s.money, 0);
          items.push({ label: `Cost per ${du.short}`, value: money(M / D) });
        } else items.push({ label: `Cost per ${du.short}`, value: 'add the amount paid at every fill-up to see this' });
        if (st.length > 1) items.push({ label: 'Best / worst stretch', value: `${L.fmt(eff(best.dist, best.fuel), 2)} / ${L.fmt(eff(worst.dist, worst.fuel), 2)} ${effLabel}` });
      }
      const days = L.daysBetween(fills[0].date, fills[fills.length - 1].date);
      const after = fills.slice(1).reduce((a, f) => a + (f.amount || 0), 0);
      items.push({ label: 'Total paid (all fill-ups)', value: money(totalSpent) });
      if (days > 0) items.push({ label: 'Fuel spend per 30 days', value: money(after / days * 30) + ` (over ${days} days)` });
      const byEnd = new Map(st.map(s => [s.to, s]));
      return {
        items,
        table: { caption: 'Fill-ups by odometer', columns: ['Date', 'Odometer', 'Fuel', 'Price per ' + (vu.short === 'L' ? 'litre' : vu.short), 'Full?', 'Stretch', effLabel],
          rows: fills.map(f => { const s = byEnd.get(f); return [L.formatDate(f.date), L.fmt(f.odo, 0), L.fmtSmart(f.fuel, 2), f.amount === null ? '—' : money(f.amount / f.fuel), f.full ? 'yes' : 'part',
            s ? `${L.fmt(s.dist, 0)} ${du.short}` : '', s ? L.fmt(eff(s.dist, s.fuel), 2) : '']; }) },
        note: 'Fill to full (until the pump clicks off) for the most accurate result. A part fill is added to the next full tank. The first full tank is only the starting point, so its fuel is not counted.'
      };
    }
  };
  return { meta, spec, readRows, stretches };
});
