(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'sleep-debt-calculator', name: 'Sleep Debt Calculator', tagline: 'Hours of sleep owed over a week',
    features: ['Hours slept each night as 6.5 or 6:30', 'Sleep debt against the sleep you need (7 to 9 hours for most adults)', 'Night-by-night table with a running total', 'A catch-up plan: extra minutes a night over the days you choose'] };

  /** "7", "6.5", "6:30" or "6h 30m" -> minutes. Blank -> null (night skipped). */
  function parseHours(value, label) {
    const s = String(value === undefined || value === null ? '' : value).trim().toLowerCase();
    if (s === '') return null;
    let m = /^(\d{1,2})\s*(?::|h)\s*(\d{1,2})\s*m?$/.exec(s);
    let mins;
    if (m) {
      const mm = L.num(m[2], label + ' (minutes)', { integer: true, min: 0, max: 59 });
      mins = Number(m[1]) * 60 + mm;
    } else {
      m = /^(\d+(?:\.\d+)?)\s*h?$/.exec(s);
      if (!m) L.fail(`${label}: enter hours like 7, 6.5 or 6:30.`);
      mins = Math.round(L.num(m[1], label) * 60);
    }
    if (mins > 24 * 60) L.fail(`${label}: a night cannot have more than 24 hours of sleep.`);
    return mins;
  }

  /** Minutes as "7 h 05 min", with a sign when asked. */
  function hm(mins, signed) {
    const a = Math.abs(Math.round(mins)), sign = signed ? (mins > 0 ? '+' : mins < 0 ? '−' : '') : '';
    return `${sign}${Math.floor(a / 60)} h ${String(a % 60).padStart(2, '0')} min`;
  }

  /** Nights [{name, slept}] against need (minutes): totals, debt (positive = owed) and the running debt per night. */
  function debt(nights, need) {
    let run = 0;
    const rows = nights.map(n => { run += need - n.slept; return { name: n.name, slept: n.slept, diff: n.slept - need, running: run }; });
    const slept = L.sum(nights.map(n => n.slept));
    return { rows, slept, needed: need * nights.length, debt: need * nights.length - slept, short: rows.filter(r => r.diff < 0).length };
  }

  const DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
  const spec = {
    inputs: [
      { id: 'need', label: 'Sleep you need a night (hours)', type: 'text', value: '8', help: 'Most adults need 7 to 9 hours; teenagers 8 to 10.' },
      { id: 'nights', label: 'Hours slept each night (leave blank to skip a night)', type: 'rows', rowName: 'night', columns: [{ id: 'day', label: 'Night' }, { id: 'slept', label: 'Hours slept', placeholder: '7:30' }],
        value: [['Mon', '6'], ['Tue', '6.5'], ['Wed', '7'], ['Thu', '5:30'], ['Fri', '7'], ['Sat', '9'], ['Sun', '8.5']].map(([day, slept]) => ({ day, slept })) },
      { id: 'days', label: 'Days to catch up over', type: 'number', value: '7' }
    ],
    compute(v) {
      const need = parseHours(v.need, 'Sleep you need');
      if (need === null) L.fail('Enter the hours of sleep you need a night, like 8.');
      if (need < 4 * 60 || need > 12 * 60) L.fail('Sleep you need should be between 4 and 12 hours.');
      const rows = Array.isArray(v.nights) ? v.nights : [];
      if (rows.length > 31) L.fail('Enter at most 31 nights.');
      const nights = [];
      rows.forEach((r, i) => {
        const name = String(r.day || '').trim().slice(0, 30) || (DAYS[i] || 'Night ' + (i + 1));
        const slept = parseHours(r.slept, name);
        if (slept !== null) nights.push({ name, slept });
      });
      if (!nights.length) L.fail('Enter the hours you slept on at least one night.');
      const days = L.num(v.days, 'Days to catch up over', { integer: true, min: 1, max: 30 });
      const d = debt(nights, need);
      const avg = d.slept / nights.length;
      const items = [
        { label: d.debt > 0 ? 'Sleep debt' : 'Sleep debt (none)', value: d.debt > 0 ? hm(d.debt) : 'None: ' + hm(-d.debt) + ' more than you need', highlight: true },
        { label: 'Slept in total', value: hm(d.slept) + ' over ' + nights.length + ' night' + (nights.length === 1 ? '' : 's') },
        { label: 'Needed in total', value: hm(d.needed) },
        { label: 'Average a night', value: hm(avg) },
        { label: 'Nights short of your need', value: d.short + ' of ' + nights.length }
      ];
      const notes = ['Extra sleep on later nights pays back debt from earlier ones in this total. Recovery is not exact: a few nights of good sleep restore alertness, but steady short sleep is best fixed by a regular bedtime.'];
      if (d.debt > 0) {
        const extra = d.debt / days;
        items.push({ label: `To catch up over ${days} day${days === 1 ? '' : 's'}`, value: `sleep ${hm(extra)} extra a night (${hm(need + extra)} in all)` });
        if (extra > 120) notes.unshift('That is more than 2 hours extra a night, which is hard to manage: spread it over more days.');
      }
      return {
        items,
        table: { caption: 'Night by night', columns: ['Night', 'Slept', 'Versus need', 'Running debt'],
          rows: d.rows.map(r => [r.name, hm(r.slept), hm(r.diff, true), r.running > 0 ? hm(r.running) : 'none']) },
        bars: d.rows.map(r => ({ label: r.name, value: r.slept / 60, max: 12, display: hm(r.slept) })),
        note: notes.join(' ')
      };
    }
  };
  return { meta, spec, parseHours, debt };
});
