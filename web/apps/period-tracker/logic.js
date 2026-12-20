(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'period-tracker', name: 'Period Tracker', tagline: 'Cycle dates and predictions stored privately',
    features: ['Log the first day of each period (and how long it lasted); saved only in this browser on your device, never uploaded', 'Average, shortest and longest cycle from your last six cycles',
      'Next periods, estimated ovulation and fertile window', 'Shows today\'s cycle day, flags a late period and cycles that vary a lot'] };

  const MAX_USED = 6; // average the most recent cycles: older ones matter less

  function parseLog(rows) {
    const blank = x => String(x === undefined || x === null ? '' : x).trim() === '';
    const out = [];
    (rows || []).forEach((r, i) => {
      const n = i + 1;
      if (blank(r.start) && blank(r.days)) return;
      const start = L.parseDate(r.start, `the start date on row ${n}`, { minYear: 2000, maxYear: 2200 });
      const days = blank(r.days) ? null : L.num(r.days, `the period length on row ${n}`, { integer: true, min: 1, max: 15 });
      out.push({ n, start, days });
    });
    out.sort((a, b) => a.start - b.start);
    for (let i = 1; i < out.length; i++) {
      const gap = L.daysBetween(out[i - 1].start, out[i].start);
      if (gap < 15) L.fail(`The periods starting ${L.formatDate(out[i - 1].start)} and ${L.formatDate(out[i].start)} are only ${gap} day${gap === 1 ? '' : 's'} apart. Log only the first day of each period.`);
    }
    return out;
  }

  /** Cycle lengths between logged starts; gaps over 60 days are treated as a missed entry and left out of the average. */
  function cycles(log) {
    const all = [];
    for (let i = 1; i < log.length; i++) all.push({ from: log[i - 1].start, length: L.daysBetween(log[i - 1].start, log[i].start) });
    return { all, used: all.filter(c => c.length <= 60).slice(-MAX_USED) };
  }

  const spec = {
    inputs: [
      { id: 'rows', label: 'Periods (first day of each)', type: 'rows', rowName: 'period', columns: [
        { id: 'start', label: 'First day', type: 'date' }, { id: 'days', label: 'Days it lasted (optional)', type: 'number' }],
        value: [{ start: '2026-08-03', days: '5' }, { start: '2026-08-31', days: '4' }, { start: '2026-09-30', days: '6' }, { start: '2026-10-27', days: '5' }, { start: '2026-11-25', days: '' }] },
      { id: 'typical', label: 'Usual cycle length if you have logged only one period (days)', type: 'number', value: '28' },
      { id: 'today', label: 'Today', type: 'date', value: () => L.todayISO() },
      { id: 'count', label: 'Periods to predict', type: 'number', value: '3' }
    ],
    compute(v) {
      const log = parseLog(v.rows);
      if (!log.length) L.fail('Add the first day of at least one period.');
      const typical = L.num(v.typical, 'Usual cycle length', { integer: true, min: 20, max: 45 });
      const today = L.parseDate(v.today, 'Today', { minYear: 2000, maxYear: 2200 });
      const count = L.num(v.count, 'Periods to predict', { integer: true, min: 1, max: 12 });
      const last = log[log.length - 1].start;
      if (today < last) L.fail('Today is before your last logged period. Check the dates.');
      const { all, used } = cycles(log);
      const avg = used.length ? L.sum(used.map(c => c.length)) / used.length : typical;
      const lens = log.filter(p => p.days !== null).map(p => p.days);
      const bleed = lens.length ? L.sum(lens) / lens.length : 5;
      const at = k => L.addDays(last, Math.round(k * avg));
      const next = at(1);
      const dayNow = L.daysBetween(last, today) + 1;
      const until = L.daysBetween(today, next);
      const ovulation = L.addDays(next, -14);
      const preds = Array.from({ length: count }, (_, i) => {
        const s = at(i + 1), o = L.addDays(s, -14);
        return [L.formatDate(s), L.formatDate(L.addDays(s, Math.round(bleed) - 1)), L.formatDate(L.addDays(o, -5)) + ' to ' + L.formatDate(o)];
      });
      const spread = used.length >= 2 ? Math.max(...used.map(c => c.length)) - Math.min(...used.map(c => c.length)) : 0;
      const skipped = all.length - all.filter(c => c.length <= 60).length;
      const notes = ['Predictions are estimates from your own past cycles. Ovulation is taken as 14 days before the next period, which varies; do not use this as birth control.'];
      if (spread > 7) notes.unshift(`Your cycles vary by ${spread} days, so predictions are less reliable. Cycles that vary by more than 7 to 9 days are worth mentioning to a doctor.`);
      if (skipped) notes.unshift(`${skipped} gap${skipped === 1 ? '' : 's'} longer than 60 days left out of the average (a missed entry, or a missed period).`);
      if (!used.length) notes.unshift(`Only one period logged, so the usual cycle length of ${typical} days is used.`);
      return {
        items: [
          { label: 'Next period expected', value: L.longDate(next), highlight: true },
          { label: until >= 0 ? 'Days until then' : 'Late by', value: until >= 0 ? String(until) : `${-until} day${until === -1 ? '' : 's'} (a period up to 7 days late is common; a pregnancy test can help)` },
          { label: 'Today is cycle day', value: String(dayNow) },
          { label: 'Average cycle', value: used.length ? `${L.fmtSmart(L.round(avg, 1), 1)} days (from ${used.length} cycle${used.length === 1 ? '' : 's'}; shortest ${Math.min(...used.map(c => c.length))}, longest ${Math.max(...used.map(c => c.length))})` : `${typical} days (your usual length)` },
          { label: 'Average period length', value: lens.length ? `${L.fmtSmart(L.round(bleed, 1), 1)} days` : 'not logged (5 days assumed)' },
          { label: 'Estimated ovulation and fertile window', value: `${L.formatDate(ovulation)}; fertile ${L.formatDate(L.addDays(ovulation, -5))} to ${L.formatDate(ovulation)}` }
        ],
        table: { caption: 'Predicted periods', columns: ['Starts', 'Ends around', 'Fertile window before it'], rows: preds },
        text: 'Past cycles\n' + (all.length ? all.map(c => `${L.formatDate(c.from)}  ${String(c.length).padStart(3)} days${c.length > 60 ? '  (left out)' : ''}`).join('\n') : 'Log a second period to see cycle lengths.'),
        note: notes.join(' ')
      };
    }
  };
  return { meta, spec, cycles, parseLog };
});
