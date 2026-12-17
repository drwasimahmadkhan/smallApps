(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'time-duration-calculator', name: 'Time Duration Calculator', tagline: 'Duration between two times',
    features: ['Times like 09:15, 17:45:30, 9 am or 5:45 pm', 'An end time earlier than the start is taken as the next day (night shifts)',
      'Optional dates for spans over several days', 'Subtract a break; result in hours and minutes, decimal hours, minutes and seconds'] };

  /** Seconds after midnight from "17:45", "17:45:30", "5 pm", "5:45 pm" or "5:45:30 pm". */
  function parseTime(s, label) {
    const t = String(s || '').trim().toLowerCase().replace(/\./g, '').replace(/\s+/g, ' ');
    if (!t) L.fail(`Enter the ${label.toLowerCase()}.`);
    let m = /^(\d{1,2})(?::(\d{2}))?(?::(\d{2}))? ?(am|pm)$/.exec(t);
    if (m) {
      const h = +m[1], mi = +(m[2] || 0), se = +(m[3] || 0);
      if (h < 1 || h > 12 || mi > 59 || se > 59) L.fail(`${label}: "${s}" is not a real time.`);
      return ((h % 12) + (m[4] === 'pm' ? 12 : 0)) * 3600 + mi * 60 + se;
    }
    m = /^(\d{1,2}):(\d{2})(?::(\d{2}))?$/.exec(t);
    if (!m) L.fail(`Write the ${label.toLowerCase()} like 09:15, 17:45:30 or 5:45 pm.`);
    const h = +m[1], mi = +m[2], se = +(m[3] || 0);
    if (h > 24 || mi > 59 || se > 59 || (h === 24 && (mi || se))) L.fail(`${label}: "${s}" is not a real time.`);
    return h * 3600 + mi * 60 + se;
  }

  function hms(sec) {
    const d = Math.floor(sec / 86400), h = Math.floor(sec % 86400 / 3600), m = Math.floor(sec % 3600 / 60), s = sec % 60;
    return [d && `${d} day${d === 1 ? '' : 's'}`, (h || d) && `${h} h`, `${m} min`, s && `${s} s`].filter(x => x !== 0 && x !== '').join(' ');
  }

  /** Seconds from start to end; without dates an earlier end time means the next day. */
  function duration(v) {
    const a = parseTime(v.startTime, 'Start time'), b = parseTime(v.endTime, 'End time');
    const blank = x => String(x === undefined || x === null ? '' : x).trim() === '';
    if (blank(v.startDate) !== blank(v.endDate)) L.fail('Give both dates, or leave both blank for times on the same day or overnight.');
    if (blank(v.startDate)) return { sec: b >= a ? b - a : b + 86400 - a, overnight: b < a };
    const da = L.parseDate(v.startDate, 'Start date', { minYear: 1900, maxYear: 2200 }), db = L.parseDate(v.endDate, 'End date', { minYear: 1900, maxYear: 2200 });
    const sec = L.daysBetween(da, db) * 86400 + b - a;
    if (sec < 0) L.fail('The end is before the start. Check the dates and times.');
    return { sec, overnight: false };
  }

  const spec = {
    inputs: [
      { id: 'startTime', label: 'Start time', type: 'time', value: '09:15' },
      { id: 'endTime', label: 'End time', type: 'time', value: '17:45' },
      { id: 'breakMin', label: 'Break to subtract (minutes)', type: 'number', value: '30' },
      { id: 'startDate', label: 'Start date (optional)', type: 'date', value: '' },
      { id: 'endDate', label: 'End date (optional)', type: 'date', value: '' }
    ],
    compute(v) {
      const brk = String(v.breakMin === undefined || v.breakMin === null ? '' : v.breakMin).trim() === '' ? 0 : L.num(v.breakMin, 'Break', { min: 0, max: 100000 });
      const d = duration(v);
      const brkSec = Math.round(brk * 60);
      if (brkSec > d.sec) L.fail('The break is longer than the time between start and end.');
      const net = d.sec - brkSec;
      const items = [{ label: brkSec ? 'Duration after the break' : 'Duration', value: hms(net), highlight: true }];
      if (brkSec) items.push({ label: 'Before the break', value: hms(d.sec) });
      items.push({ label: 'Decimal hours', value: L.fmt(net / 3600, 2) + ' h' },
        { label: 'Total minutes', value: L.fmtSmart(net / 60, 2) + ' min' }, { label: 'Total seconds', value: L.fmt(net, 0) + ' s' });
      return {
        items,
        note: d.overnight ? 'The end time is earlier than the start, so it is taken as the next day (an overnight span).' : ''
      };
    }
  };
  return { meta, spec, parseTime, duration, hms };
});
