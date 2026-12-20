(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'blood-sugar-log', name: 'Blood Sugar Log', tagline: 'Track glucose readings with averages',
    features: ['Log fasting, before-meal, after-meal, bedtime and random readings; kept in this browser only', 'Works in mg/dL or mmol/L and shows both',
      'Average overall and by type, time in target, lows and highs', 'Estimated A1c from your average (ADAG formula)'] };

  const MGDL_PER_MMOL = 18.0182; // 1 mmol/L of glucose = 18.0182 mg/dL (molar mass 180.16 g/mol)
  const LOW = 70; // mg/dL: level 1 hypoglycaemia (3.9 mmol/L)
  // fastLo-fastHi: fasting and before-meal range (inclusive); highFrom: first value counted high at other times.
  const TARGETS = {
    ada: { name: 'ADA targets for diabetes', fastLo: 80, fastHi: 130, highFrom: 180 },
    normal: { name: 'Usual range without diabetes', fastLo: 70, fastHi: 99, highFrom: 140 },
    pregnancy: { name: 'Pregnancy (gestational) targets', fastLo: 70, fastHi: 95, highFrom: 121 }
  };
  const WHEN = { fasting: 'Fasting', before: 'Before a meal', after: '2 hours after a meal', bedtime: 'Bedtime', random: 'Random' };

  /** 'Low', 'Below target', 'In target' or 'High' for one reading in mg/dL. Fasting and before-meal use the fasting range; the rest use the after-meal limit. */
  function status(raw, when, t) {
    const mg = Math.round(raw); // judge the whole mg/dL value a meter shows, so 179.6 (from mmol/L) is not "in target" while showing 180
    if (mg < LOW) return 'Low';
    if (when === 'fasting' || when === 'before') return mg > t.fastHi ? 'High' : mg < t.fastLo ? 'Below target' : 'In target';
    return mg >= t.highFrom ? 'High' : 'In target';
  }
  /** Estimated A1c (%) from mean glucose in mg/dL: Nathan et al. 2008 (ADAG), A1c = (mean + 46.7) / 28.7. */
  function eA1c(meanMg) { return (meanMg + 46.7) / 28.7; }

  const spec = {
    inputs: [
      { id: 'rows', label: 'Readings', type: 'rows', rowName: 'reading', columns: [
        { id: 'date', label: 'Date', type: 'date' }, { id: 'time', label: 'Time', type: 'time' },
        { id: 'when', label: 'When', type: 'select', value: 'fasting', options: Object.keys(WHEN).map(k => ({ value: k, label: WHEN[k] })) },
        { id: 'value', label: 'Reading', type: 'number' }],
        value: [{ date: '2026-12-01', time: '07:00', when: 'fasting', value: '110' }, { date: '2026-12-01', time: '15:30', when: 'after', value: '160' },
          { date: '2026-12-02', time: '07:05', when: 'fasting', value: '124' }] },
      { id: 'unit', label: 'Unit of your meter', type: 'select', value: 'mgdl', options: [{ value: 'mgdl', label: 'mg/dL (used in Pakistan, India, US)' }, { value: 'mmol', label: 'mmol/L (UK, Europe)' }] },
      { id: 'targets', label: 'Target ranges', type: 'select', value: 'ada', options: [
        { value: 'ada', label: 'Diabetes (ADA): fasting 80-130, after meals below 180 mg/dL' }, { value: 'normal', label: 'Without diabetes: fasting 70-99, after meals below 140 mg/dL' },
        { value: 'pregnancy', label: 'Pregnancy: fasting up to 95, 2 h after meals up to 120 mg/dL' }] },
      { id: 'period', label: 'Summarise', type: 'select', value: 'all', options: [{ value: 'all', label: 'All readings' }, { value: '7', label: 'Last 7 days of the log' }, { value: '30', label: 'Last 30 days of the log' }] }
    ],
    compute(v) {
      const mmol = L.choice({ mgdl: false, mmol: true }, v.unit, 'unit');
      const t = L.choice(TARGETS, v.targets, 'target range');
      const days = L.choice({ all: 0, 7: 7, 30: 30 }, v.period, 'period');
      const show = mg => mmol ? L.fmt(mg / MGDL_PER_MMOL, 1) + ' mmol/L' : L.fmt(mg, 0) + ' mg/dL';
      const other = mg => mmol ? L.fmt(mg, 0) + ' mg/dL' : L.fmt(mg / MGDL_PER_MMOL, 1) + ' mmol/L';
      const blank = x => String(x === undefined || x === null ? '' : x).trim() === '';
      const all = [];
      (v.rows || []).forEach((r, i) => {
        const n = i + 1;
        if (blank(r.value) && blank(r.date)) return;
        const date = L.parseDate(r.date, `the date on row ${n}`, { minYear: 1900, maxYear: 2200 });
        const time = String(r.time || '').trim();
        if (time && !/^([01]\d|2[0-3]):[0-5]\d$/.test(time)) L.fail(`Row ${n}: enter the time like 07:30 (24-hour), or leave it blank.`);
        const when = r.when || 'random';
        L.choice(WHEN, when, `reading type on row ${n}`);
        const x = L.num(r.value, `the reading on row ${n}`, { positive: true });
        if (!mmol && x < 15) L.fail(`Row ${n}: ${x} mg/dL is too low to be real. Is your meter in mmol/L? Change the unit.`);
        if (mmol && x > 60) L.fail(`Row ${n}: ${x} mmol/L is too high to be real. Is your meter in mg/dL? Change the unit.`);
        const mg = mmol ? x * MGDL_PER_MMOL : x;
        if (mg > 1000) L.fail(`Row ${n}: the reading is above what meters can show. Check it.`);
        all.push({ date, time, when, mg });
      });
      if (!all.length) L.fail('Add at least one reading with a date and a number.');
      all.sort((a, b) => a.date - b.date || a.time.localeCompare(b.time));
      const last = all[all.length - 1].date;
      const used = days ? all.filter(r => L.daysBetween(r.date, last) < days) : all;
      const mean = a => a.length ? L.sum(a) / a.length : NaN;
      const avg = mean(used.map(r => r.mg));
      const fast = used.filter(r => r.when === 'fasting'), after = used.filter(r => r.when === 'after');
      const st = used.map(r => status(r.mg, r.when, t));
      const inT = st.filter(s => s === 'In target').length, lows = st.filter(s => s === 'Low').length, highs = st.filter(s => s === 'High').length;
      return {
        items: [
          { label: `Average of ${used.length} reading${used.length === 1 ? '' : 's'}`, value: `${show(avg)} (${other(avg)})`, highlight: true },
          { label: 'Average fasting', value: fast.length ? show(mean(fast.map(r => r.mg))) : 'no fasting readings' },
          { label: 'Average 2 hours after meals', value: after.length ? show(mean(after.map(r => r.mg))) : 'no after-meal readings' },
          { label: 'In target', value: `${inT} of ${used.length} (${L.fmt(inT / used.length * 100, 0)}%)` },
          { label: 'Lows (below 70 mg/dL, 3.9 mmol/L)', value: String(lows) },
          { label: 'Highs', value: String(highs) },
          { label: 'Lowest and highest', value: show(Math.min(...used.map(r => r.mg))) + ' and ' + show(Math.max(...used.map(r => r.mg))) },
          { label: 'Estimated A1c from this average', value: L.fmt(eA1c(avg), 1) + '%' }
        ],
        table: { caption: 'Readings', columns: ['Date', 'Time', 'When', 'Reading', 'Status'],
          rows: all.map(r => [L.formatDate(r.date), r.time || '—', WHEN[r.when], show(r.mg), status(r.mg, r.when, t)]) },
        bars: [{ label: 'In target', value: inT, display: String(inT) }, { label: 'High', value: highs, display: String(highs) }, { label: 'Low', value: lows, display: String(lows) }],
        note: `Targets: ${t.name}. The estimated A1c is only a rough guide: it assumes readings spread over about 3 months and through the day, while finger-stick logs lean towards fasting readings. Your lab HbA1c is the real number. If you have a low with shaking, sweating or confusion, take 15 g of fast sugar and recheck after 15 minutes.`
      };
    }
  };
  return { meta, spec, status, eA1c, MGDL_PER_MMOL };
});
