(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'pregnancy-due-date-calculator', name: 'Pregnancy Due Date Calculator', tagline: 'Due date and week-by-week progress',
    features: ['From last period, conception date or IVF transfer', 'Adjusts for cycle length', 'Current week, trimester and days to go', 'Key dates: scans and trimesters'] };
  function lmpFrom(v) {
    const d = L.parseDate(v.date, 'Date');
    if (v.method === 'lmp') { const cycle = L.num(v.cycle, 'Cycle length', { integer: true, min: 20, max: 45 }); return L.addDays(d, cycle - 28); }
    if (v.method === 'conception') return L.addDays(d, -14);
    if (v.method !== 'ivf') L.fail('Choose what to calculate from.');
    const embryo = Number(v.embryo || 5);
    if (embryo !== 3 && embryo !== 5) L.fail('Choose a day 3 or day 5 embryo.');
    return L.addDays(d, -(14 + embryo)); // IVF transfer: due = transfer + 266 - embryo age
  }
  function plan(lmp, today) {
    const due = L.addDays(lmp, 280), days = L.daysBetween(lmp, today);
    return { due, days, weeks: Math.floor(days / 7), rem: days % 7, left: L.daysBetween(today, due) };
  }
  const spec = {
    inputs: [
      { id: 'method', label: 'Calculate from', type: 'select', value: 'lmp', options: [{ value: 'lmp', label: 'First day of last period' }, { value: 'conception', label: 'Conception date' }, { value: 'ivf', label: 'IVF transfer date' }] },
      { id: 'date', label: 'Date', type: 'date', value: () => L.formatDate(L.addDays(L.parseDate(L.todayISO()), -70)) },
      { id: 'cycle', label: 'Usual cycle length (days, for last period)', type: 'number', value: '28' },
      { id: 'embryo', label: 'Embryo age at transfer (IVF)', type: 'select', value: '5', options: [{ value: '3', label: 'Day 3' }, { value: '5', label: 'Day 5' }] },
      { id: 'today', label: 'Today', type: 'date', value: () => L.todayISO() }
    ],
    compute(v) {
      const lmp = lmpFrom(v), today = L.parseDate(v.today, 'Today'), p = plan(lmp, today);
      if (p.days < 0) L.fail('The date is in the future.');
      if (p.days > 44 * 7) L.fail('That date is more than 44 weeks ago. Please check it.');
      const tri = p.weeks < 13 ? 'First' : p.weeks < 27 ? 'Second' : 'Third';
      const at = w => L.longDate(L.addDays(lmp, w * 7));
      return {
        items: [{ label: 'Estimated due date', value: L.longDate(p.due), highlight: true }, { label: 'Now', value: `${p.weeks} weeks ${p.rem} days (${tri} trimester)` },
          { label: p.left >= 0 ? 'Days to go' : 'Days past due date', value: String(Math.abs(p.left)) },
          { label: 'Likely arrival window (weeks 37-42)', value: L.formatDate(L.addDays(lmp, 259)) + ' to ' + L.formatDate(L.addDays(lmp, 294)) },
          { label: 'Estimated conception', value: L.longDate(L.addDays(lmp, 14)) }],
        table: { caption: 'Key dates', columns: ['When', 'Date'], rows: [['Dating scan window (weeks 11-14)', at(11) + ' to ' + at(14)], ['Anomaly scan (around week 20)', at(20)], ['Second trimester starts (week 13)', at(13)], ['Third trimester starts (week 27)', at(27)], ['Full term (week 37)', at(37)]] },
        bars: [{ label: 'Progress', value: Math.min(100, p.days * 100 / 280), max: 100 }],
        note: 'An estimate: only about 1 in 25 babies arrive on the due date. Your doctor or midwife may adjust it after the first scan.'
      };
    }
  };
  return { meta, spec, lmpFrom, plan };
});
