(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'timesheet-calculator', name: 'Timesheet Calculator', tagline: 'Weekly hours from start and end times with breaks',
    features: ['Start and end times in 24-hour (17:30) or 12-hour (5:30 pm) form', 'Unpaid break minutes per day; night shifts that end after midnight',
      'Daily and weekly totals in hours:minutes and decimal hours', 'Optional pay with overtime above a weekly limit you set'] };

  /** "9:05", "17:30", "5:30 pm", "12 am" -> minutes after midnight. */
  function parseClock(s, label) {
    const t = String(s || '').trim().toLowerCase().replace(/\./g, '');
    let m = /^(\d{1,2})(?::(\d{2}))?\s*(am|pm)$/.exec(t);
    if (m) {
      const h = Number(m[1]), mi = Number(m[2] || 0);
      if (h < 1 || h > 12 || mi > 59) L.fail(`${label}: "${s}" is not a real time.`);
      return (h % 12 + (m[3] === 'pm' ? 12 : 0)) * 60 + mi;
    }
    m = /^(\d{1,2}):(\d{2})$/.exec(t);
    if (!m) L.fail(`${label}: enter a time like 09:00, 17:30 or 5:30 pm.`);
    const h = L.num(m[1], label, { integer: true, min: 0, max: 23 }), mi = L.num(m[2], label, { integer: true, min: 0, max: 59 });
    return h * 60 + mi;
  }
  const hm = mins => { const sign = mins < 0 ? '-' : ''; const a = Math.abs(mins); return `${sign}${Math.floor(a / 60)}:${String(a % 60).padStart(2, '0')}`; };

  function day(r, i) {
    const name = String(r.day || '').trim() || `Row ${i + 1}`;
    const start = parseClock(r.start, `${name} start`), end = parseClock(r.end, `${name} end`);
    const br = String(r.break === undefined ? '' : r.break).trim();
    if (br !== '' && !/^\d+$/.test(br)) L.fail(`${name}: break must be whole minutes, like 30.`);
    const brk = br === '' ? 0 : L.num(br, `${name} break`, { integer: true, min: 0, max: 1440 });
    let span = end - start;
    if (span <= 0) span += 1440; // ends after midnight (same start and end = a 24-hour shift)
    if (brk >= span) L.fail(`${name}: the break (${brk} min) is as long as the shift (${hm(span)}).`);
    return { name, start, end, brk, mins: span - brk, overnight: end <= start };
  }

  function strictMoney(value, label) {
    const s = String(value === undefined || value === null ? '' : value).trim();
    if (s === '') return null;
    if (!/^(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?$/.test(s)) L.fail(`Enter a plain number for ${label}, like 850 or 1,200.50.`);
    return L.num(s, label, { min: 0, max: 1e7 });
  }

  const spec = {
    inputs: [
      { id: 'days', label: 'Days worked (leave a row blank to skip it)', type: 'rows', rowName: 'day', columns: [
        { id: 'day', label: 'Day' }, { id: 'start', label: 'Start', placeholder: '09:00' }, { id: 'end', label: 'End', placeholder: '17:30' }, { id: 'break', label: 'Break (min)', type: 'number' }],
        value: [{ day: 'Mon', start: '09:00', end: '17:30', break: '30' }, { day: 'Tue', start: '08:45', end: '17:15', break: '45' }, { day: 'Wed', start: '9:00 am', end: '6:00 pm', break: '60' },
          { day: 'Thu', start: '09:00', end: '17:00', break: '30' }, { day: 'Fri', start: '09:00', end: '13:00', break: '' }, { day: 'Sat', start: '', end: '', break: '' }] },
      { id: 'rate', label: 'Hourly rate (optional)', type: 'number', value: '' },
      { id: 'limit', label: 'Overtime after this many hours a week', type: 'number', value: '40', help: 'Use the limit in your contract or local labour law.' },
      { id: 'ot', label: 'Overtime pay multiplier', type: 'number', value: '1.5', help: 'Example: 1.5 pays time and a half; some rules use 2.' }
    ],
    compute(v) {
      const rows = (v.days || []).filter(r => String(r.start || '').trim() || String(r.end || '').trim());
      if (!rows.length) L.fail('Fill in the start and end time of at least one day.');
      if (rows.length > 62) L.fail('Use at most 62 rows.');
      const days = rows.map(day);
      const total = L.sum(days.map(d => d.mins));
      const limit = L.num(v.limit, 'Overtime limit', { min: 0, max: 168 }) * 60;
      const mult = L.num(v.ot, 'Overtime multiplier', { min: 1, max: 5 });
      const rate = strictMoney(v.rate, 'Hourly rate');
      const ot = Math.max(0, total - limit), reg = total - ot;
      const items = [
        { label: 'Total hours', value: `${hm(total)} (${L.fmt(total / 60, 2)} h)` },
        { label: 'Regular hours', value: `${hm(reg)} (${L.fmt(reg / 60, 2)} h)` },
        { label: 'Overtime hours', value: `${hm(ot)} (${L.fmt(ot / 60, 2)} h)` },
        { label: 'Days worked', value: String(days.length) + `, average ${hm(Math.round(total / days.length))} a day` }
      ];
      if (rate !== null) {
        const pay = reg / 60 * rate + ot / 60 * rate * mult;
        items.push({ label: 'Pay', value: L.fmt(pay, 2) }, { label: 'Of which overtime', value: L.fmt(ot / 60 * rate * mult, 2) });
      }
      return {
        items,
        table: { columns: ['Day', 'Start', 'End', 'Break', 'Hours', 'Decimal'],
          rows: days.map(d => [d.name, hm(d.start).padStart(5, '0'), hm(d.end).padStart(5, '0') + (d.overnight ? ' (+1 day)' : ''), d.brk + ' min', hm(d.mins), L.fmt(d.mins / 60, 2)]) },
        note: 'Decimal hours: 7:45 is 7.75 h. An end time earlier than the start is read as the next day (a night shift).'
      };
    }
  };
  return { meta, spec, parseClock, day };
});
