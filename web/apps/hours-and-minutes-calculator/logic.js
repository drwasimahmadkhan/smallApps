(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'hours-and-minutes-calculator', name: 'Hours and Minutes Calculator', tagline: 'Add and subtract time durations',
    features: ['One duration per line: 2:30, 1:20:45, 1h 30m, 90 min or 1.5 h', 'Start a line with - to subtract it', 'Multiply the total (e.g. a daily time by 22 working days)',
      'Total as hours:minutes, decimal hours, minutes and days'] };

  const UNIT = { d: 86400, day: 86400, days: 86400, h: 3600, hr: 3600, hrs: 3600, hour: 3600, hours: 3600, m: 60, min: 60, mins: 60, minute: 60, minutes: 60,
    s: 1, sec: 1, secs: 1, second: 1, seconds: 1 };
  const NUM = '(?:\\d{1,3}(?:,\\d{3})+|\\d+)(?:\\.\\d+)?|\\.\\d+';

  /** One line -> seconds (signed). `plain` is the unit of a bare number: 'min' or 'h'. */
  function parseLine(line, plain, n) {
    let s = line.trim().toLowerCase();
    let sign = 1;
    if (s[0] === '-' || s[0] === '+' || s[0] === '−') { if (s[0] !== '+') sign = -1; s = s.slice(1).trim(); }
    if (!s) L.fail(`Line ${n}: a sign with no time after it.`);
    let m = /^(\d+):(\d{1,2})(?::(\d{1,2}))?$/.exec(s);
    if (m) {
      const h = L.num(m[1], `Line ${n} hours`, { max: 1e6 }), mi = Number(m[2]), se = m[3] === undefined ? 0 : Number(m[3]);
      if (mi > 59 || se > 59) L.fail(`Line ${n}: minutes and seconds after ":" must be 0 to 59 (write 2:75 as 3:15 or 2h 75m).`);
      return sign * (h * 3600 + mi * 60 + se);
    }
    if (new RegExp('^(?:' + NUM + ')$').test(s)) return sign * Math.round(L.num(s, `Line ${n}`, { max: 1e8 }) * (plain === 'h' ? 3600 : 60));
    const re = new RegExp('(' + NUM + ')\\s*([a-z]+)\\s*', 'gy');
    let total = 0, used = 0, seen = new Set();
    while ((m = re.exec(s)) !== null) {
      if (!Object.hasOwn(UNIT, m[2])) L.fail(`Line ${n}: unknown unit "${m[2]}". Use h, min or s (or days).`);
      if (seen.has(UNIT[m[2]])) L.fail(`Line ${n}: the same unit appears twice.`);
      seen.add(UNIT[m[2]]);
      total += L.num(m[1], `Line ${n}`, { max: 1e8 }) * UNIT[m[2]];
      used = re.lastIndex;
    }
    if (!seen.size || used !== s.length) L.fail(`Line ${n}: write a duration like 2:30, 1h 30m, 45 min or 1.5 h.`);
    return sign * Math.round(total);
  }

  function hms(sec, showSec) {
    const sign = sec < 0 ? '-' : '', a = Math.abs(sec);
    const h = Math.floor(a / 3600), m = Math.floor(a % 3600 / 60), s = a % 60;
    return sign + h.toLocaleString('en-US') + ':' + String(m).padStart(2, '0') + (showSec ? ':' + String(s).padStart(2, '0') : '');
  }
  function words(sec) {
    const sign = sec < 0 ? 'minus ' : '', a = Math.abs(sec);
    const d = Math.floor(a / 86400), h = Math.floor(a % 86400 / 3600), m = Math.floor(a % 3600 / 60), s = a % 60;
    const parts = [[d, 'day'], [h, 'hour'], [m, 'minute'], [s, 'second']].filter(([x]) => x).map(([x, u]) => `${x.toLocaleString('en-US')} ${u}${x === 1 ? '' : 's'}`);
    return parts.length ? sign + parts.join(', ') : '0 minutes';
  }

  const spec = {
    inputs: [
      { id: 'lines', label: 'Durations (one per line; start with - to subtract)', type: 'textarea', rows: 8, value: '2:30\n1h 45m\n-0:20\n50 min' },
      { id: 'plain', label: 'A number on its own means', type: 'select', value: 'min', options: [{ value: 'min', label: 'Minutes' }, { value: 'h', label: 'Hours' }] },
      { id: 'times', label: 'Multiply the total by', type: 'number', value: '1' }
    ],
    compute(v) {
      if (!Object.hasOwn({ min: 1, h: 1 }, v.plain || 'min')) L.fail('Choose what a plain number means.');
      const text = String(v.lines || '');
      if (text.length > 100000) L.fail('Use at most 100,000 characters.');
      const lines = L.lines(text).map((l, i) => [l.trim(), i + 1]).filter(([l]) => l !== '');
      if (!lines.length) L.fail('Type at least one duration, like 2:30.');
      if (lines.length > 1000) L.fail('Use at most 1,000 lines.');
      const tStr = String(v.times === undefined ? '' : v.times).trim();
      if (!/^(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?$|^\.\d+$/.test(tStr)) L.fail('Enter a plain number to multiply by, like 5 or 22.');
      const times = L.num(tStr, 'Multiply by', { min: 0, max: 10000 });
      let run = 0;
      const rows = lines.map(([l, n]) => { const s = parseLine(l, v.plain || 'min', n); run += s; return [n, l, hms(s, s % 60 !== 0), hms(run, run % 60 !== 0)]; });
      const sum = run, total = Math.round(sum * times);
      if (Math.abs(total) > 1e11) L.fail('The total is too large.');
      const showSec = rows.some(r => r[2].split(':').length === 3) || total % 60 !== 0;
      return {
        items: [
          { label: times === 1 ? 'Total' : `Total × ${L.fmtSmart(times, 4)}`, value: hms(total, showSec) },
          { label: 'Decimal hours', value: L.fmt(total / 3600, 2) },
          { label: 'Total minutes', value: L.fmtSmart(total / 60, 2) },
          { label: 'In words', value: words(total) },
          ...(times === 1 ? [] : [{ label: 'Sum before multiplying', value: hms(sum, sum % 60 !== 0) }])
        ],
        table: { columns: ['Line', 'Entered', 'Duration', 'Running total'], rows },
        note: 'Hours:minutes, not a clock time: 25:30 means 25 hours 30 minutes.'
      };
    }
  };
  return { meta, spec, parseLine, hms };
});
