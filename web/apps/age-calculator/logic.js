(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'age-calculator', name: 'Age Calculator', tagline: 'Exact age in years, months and days',
    features: ['Exact age on any date', 'Total months, weeks and days lived', 'Days until next birthday and the weekday it falls on', 'Handles 29 February birthdays'] };
  function age(birthISO, onISO) {
    const b = L.parseDate(birthISO, 'Date of birth'), on = L.parseDate(onISO, 'Age on date');
    if (on < b) L.fail('The date of birth must be before the "age on" date.');
    const ymd = L.ymdDiff(b, on);
    let next = L.addMonths(b, 12 * (ymd.years + 1));
    if (ymd.months === 0 && ymd.days === 0) next = on;
    const days = L.daysBetween(b, on);
    return { ymd, days, weeks: Math.floor(days / 7), months: ymd.years * 12 + ymd.months, nextBirthday: next, untilNext: L.daysBetween(on, next) };
  }
  const spec = {
    inputs: [
      { id: 'dob', label: 'Date of birth', type: 'date', value: '1990-06-15' },
      { id: 'on', label: 'Age on date', type: 'date', value: L.todayISO() }
    ],
    compute(v) {
      const r = age(v.dob, v.on), y = r.ymd;
      return { items: [
        { label: 'Age', value: `${y.years} years, ${y.months} months, ${y.days} days` },
        { label: 'Next birthday', value: r.untilNext === 0 ? 'Today! Happy birthday' : `${L.longDate(r.nextBirthday)} (in ${r.untilNext} days)` },
        { label: 'Total months', value: L.fmt(r.months, 0) }, { label: 'Total weeks', value: L.fmt(r.weeks, 0) }, { label: 'Total days', value: L.fmt(r.days, 0) }] };
    }
  };
  return { meta, spec, age };
});
