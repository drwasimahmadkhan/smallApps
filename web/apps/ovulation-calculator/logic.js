(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'ovulation-calculator', name: 'Ovulation Calculator', tagline: 'Fertile window from cycle length',
    features: ['Estimated ovulation day from the first day of your last period and your usual cycle length', 'Fertile window (the 5 days before ovulation and the day itself) and the 3 most fertile days',
      'Adjustable luteal phase for people who know theirs', 'Dates for the next cycles, with next period and earliest pregnancy test date'] };

  /**
   * One cycle starting on `start`: ovulation is `luteal` days before the next period,
   * so it falls on cycle day (cycle - luteal + 1). The fertile window is the 5 days
   * before ovulation plus ovulation day (sperm survive up to about 5 days).
   */
  function cycleDates(start, cycle, luteal) {
    const next = L.addDays(start, cycle);
    const ovulation = L.addDays(next, -luteal);
    return { start, ovulation, fertileFrom: L.addDays(ovulation, -5), fertileTo: ovulation,
      peakFrom: L.addDays(ovulation, -2), next, testFrom: next, cycleDay: cycle - luteal + 1 };
  }

  const spec = {
    inputs: [
      { id: 'lmp', label: 'First day of your last period', type: 'date', value: () => L.formatDate(L.addDays(L.parseDate(L.todayISO()), -7)) },
      { id: 'cycle', label: 'Usual cycle length (days)', type: 'number', value: '28', help: 'From the first day of one period to the first day of the next. Most cycles are 21 to 35 days.' },
      { id: 'luteal', label: 'Luteal phase (days from ovulation to next period)', type: 'number', value: '14', help: 'Leave at 14 unless you have tracked yours; it is usually 11 to 16 days.' },
      { id: 'count', label: 'Cycles to show', type: 'number', value: '3' }
    ],
    compute(v) {
      const lmp = L.parseDate(v.lmp, 'First day of your last period', { minYear: 1900, maxYear: 2200 });
      const cycle = L.num(v.cycle, 'Cycle length', { integer: true, min: 20, max: 45 });
      const luteal = L.num(v.luteal, 'Luteal phase', { integer: true, min: 9, max: 18 });
      if (cycle - luteal < 7) L.fail('The luteal phase is too long for this cycle length: ovulation would fall during the period. Check both numbers.');
      const count = L.num(v.count, 'Cycles to show', { integer: true, min: 1, max: 12 });
      const cycles = [];
      let start = lmp;
      for (let i = 0; i < count; i++) { const c = cycleDates(start, cycle, luteal); cycles.push(c); start = c.next; }
      const c = cycles[0], d = L.formatDate;
      return {
        items: [
          { label: 'Estimated ovulation', value: L.longDate(c.ovulation) + ` (cycle day ${c.cycleDay})`, highlight: true },
          { label: 'Fertile window', value: L.longDate(c.fertileFrom) + ' to ' + L.longDate(c.fertileTo) },
          { label: 'Most fertile days', value: d(c.peakFrom) + ' to ' + d(c.ovulation) },
          { label: 'Next period expected', value: L.longDate(c.next) },
          { label: 'Earliest reliable pregnancy test', value: L.longDate(c.testFrom) + ' (the day your period is due)' }
        ],
        table: { caption: 'Next cycles', columns: ['Period starts', 'Fertile window', 'Ovulation', 'Next period'],
          rows: cycles.map(x => [d(x.start), d(x.fertileFrom) + ' to ' + d(x.fertileTo), d(x.ovulation), d(x.next)]) },
        note: 'An estimate from the calendar only. Real ovulation can move by several days from cycle to cycle, so do not rely on this as birth control. Ovulation tests or temperature tracking are more precise; see a doctor if cycles are very irregular or you have been trying for a year (6 months if over 35).'
      };
    }
  };
  return { meta, spec, cycleDates };
});
