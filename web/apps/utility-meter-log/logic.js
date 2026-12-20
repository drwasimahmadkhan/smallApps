(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'utility-meter-log', name: 'Utility Meter Log', tagline: 'Track electricity and gas readings',
    features: ['Log meter readings for electricity, gas and water', 'Units used and units per day between readings', 'Projects a 30-day month at your latest rate', 'Warns before you pass a monthly unit limit you set', 'Rough cost from the price per unit you enter']
  };

  const METERS = { electricity: 'Electricity', gas: 'Gas', water: 'Water' };
  function blank(x) { return x === undefined || x === null || String(x).trim() === ''; }
  const f2 = n => L.fmtSmart(L.round(n, 2), 2);

  const spec = {
    inputs: [
      { id: 'readings', label: 'Meter readings', type: 'rows', rowName: 'reading', columns: [
        { id: 'date', label: 'Date (YYYY-MM-DD)', placeholder: '2026-12-01' },
        { id: 'meter', label: 'Meter', type: 'select', value: 'electricity', options: Object.keys(METERS).map(k => ({ value: k, label: METERS[k] })) },
        { id: 'reading', label: 'Reading on the meter', type: 'number' }],
        value: [
          { date: '2026-09-01', meter: 'electricity', reading: '12450' }, { date: '2026-10-01', meter: 'electricity', reading: '12780' },
          { date: '2026-11-01', meter: 'electricity', reading: '13010' }, { date: '2026-12-01', meter: 'electricity', reading: '13185' },
          { date: '2026-09-01', meter: 'gas', reading: '4520' }, { date: '2026-10-01', meter: 'gas', reading: '4552' },
          { date: '2026-11-01', meter: 'gas', reading: '4590' }, { date: '2026-12-01', meter: 'gas', reading: '4648' }] },
      { id: 'elecRate', label: 'Electricity price per unit (Rs, example: use your bill)', type: 'number', value: '55' },
      { id: 'gasRate', label: 'Gas price per meter unit (Rs, example: use your bill)', type: 'number', value: '60' },
      { id: 'waterRate', label: 'Water price per meter unit (Rs, optional)', type: 'number', value: '' },
      { id: 'limit', label: 'Electricity units to stay under in a month (optional)', type: 'number', value: '200' }
    ],
    compute(v) {
      const rate = { electricity: v.elecRate, gas: v.gasRate, water: v.waterRate };
      for (const k of Object.keys(rate)) rate[k] = blank(rate[k]) ? null : L.num(rate[k], `the ${METERS[k].toLowerCase()} price per unit`, { min: 0, max: 100000 });
      const limit = blank(v.limit) ? null : L.num(v.limit, 'the monthly unit limit', { positive: true, max: 1e7 });
      const rows = (v.readings || []).filter(r => !blank(r.date) || !blank(r.reading));
      if (rows.length > 5000) L.fail('Enter at most 5,000 readings.');
      const by = new Map();
      rows.forEach((r, i) => {
        const n = i + 1;
        const meter = L.choice(METERS, blank(r.meter) ? 'electricity' : String(r.meter), `meter on row ${n}`);
        const date = L.parseDate(r.date, `the date on row ${n}`, { minYear: 1900, maxYear: 2200 });
        const reading = L.num(r.reading, `the reading on row ${n}`, { min: 0, max: 1e9 });
        if (!by.has(meter)) by.set(meter, []);
        by.get(meter).push({ date, reading });
      });
      const items = [], table = [], bars = [];
      let monthCost = 0, costKnown = false, periods = 0;
      for (const key of Object.keys(METERS)) {
        const name = METERS[key], list = (by.get(name) || []).sort((a, b) => a.date - b.date);
        if (!list.length) continue;
        if (list.length < 2) { items.push({ label: name, value: 'Add a second reading to see units used' }); continue; }
        for (let i = 1; i < list.length; i++) {
          const a = list[i - 1], b = list[i], days = L.daysBetween(a.date, b.date), used = b.reading - a.reading;
          if (days === 0) L.fail(`${name} has two readings on ${L.formatDate(b.date)}. Keep one reading per day.`);
          if (used < 0) L.fail(`${name} reading on ${L.formatDate(b.date)} (${L.fmtSmart(b.reading)}) is lower than the one before (${L.fmtSmart(a.reading)}). Check it; if the meter was changed, start a new log.`);
          const cost = rate[key] === null ? null : used * rate[key];
          table.push([name, L.formatDate(a.date), L.formatDate(b.date), String(days), f2(used), f2(used / days), cost === null ? '—' : L.fmt(cost, 0)]);
          if (key === 'electricity') bars.push({ label: `to ${L.formatDate(b.date)}`, value: L.round(used / days, 2), display: f2(used / days) + ' a day' });
          periods++;
        }
        const first = list[0], last = list[list.length - 1], prev = list[list.length - 2];
        const days = L.daysBetween(first.date, last.date), used = last.reading - first.reading;
        const latestPerDay = (last.reading - prev.reading) / L.daysBetween(prev.date, last.date);
        const month = latestPerDay * 30;
        items.push({ label: `${name} used`, value: `${f2(used)} units in ${days} days (${f2(used / days)} a day)` });
        let est = `${f2(latestPerDay)} a day, about ${L.fmt(month, 0)} units in 30 days`;
        if (rate[key] !== null) { est += `, about Rs ${L.fmt(month * rate[key], 0)}`; monthCost += month * rate[key]; costKnown = true; }
        items.push({ label: `${name} at the latest rate`, value: est });
        if (key === 'electricity' && limit !== null) {
          const m = L.round(month, 0);
          items.push({ label: m <= limit ? `Within your ${L.fmtSmart(limit)}-unit limit` : `Over your ${L.fmtSmart(limit)}-unit limit`,
            value: m <= limit ? `${L.fmt(limit - month, 0)} units to spare, or ${f2(limit / 30)} a day` : `by about ${L.fmt(month - limit, 0)} units; cut to ${f2(limit / 30)} units a day` });
        }
      }
      if (!periods) L.fail('Add at least two readings of the same meter to see how much you used.');
      if (costKnown) items.push({ label: 'Rough cost of a 30-day month', value: 'Rs ' + L.fmt(monthCost, 0) });
      return { items, bars, table: { caption: 'Use between readings', columns: ['Meter', 'From', 'To', 'Days', 'Units used', 'Per day', 'Cost (Rs)'], rows: table },
        note: 'Costs use one flat price per unit. Real bills add fixed charges and taxes, and electricity prices change with slabs, so treat the rupee figures as a guide. Read the meter on the same day each month for the clearest picture.' };
    }
  };
  return { meta, spec };
});
