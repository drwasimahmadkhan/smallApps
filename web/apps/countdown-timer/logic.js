(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'countdown-timer',
    name: 'Countdown Timer',
    tagline: 'Count down to any date and time',
    features: ['Days, hours, minutes and seconds left to any date and time', 'Ticks every second while the page is open, or count from a start time you choose',
      'Also in total days, hours, minutes, seconds and in weeks', 'Counts up how long ago once the moment has passed']
  };
  const MIN_YEAR = 1900, MAX_YEAR = 2200;

  /**
   * Read "YYYY-MM-DDTHH:MM[:SS]" (or a space instead of T, or a date alone = midnight) as a wall-clock time.
   * Returned as milliseconds on a time-zone-free scale, so the gap between two times is exact.
   */
  function parseDateTime(value, label) {
    const s = String(value === undefined || value === null ? '' : value).trim();
    const m = /^(\d{4}-\d{2}-\d{2})(?:[T ](\d{1,2}):(\d{2})(?::(\d{2}))?)?$/.exec(s);
    if (!m) L.fail(`Enter ${label} as a date and time, like 2027-01-01 09:30.`);
    const d = L.parseDate(m[1], label);
    const h = m[2] === undefined ? 0 : Number(m[2]), min = m[3] === undefined ? 0 : Number(m[3]), sec = m[4] === undefined ? 0 : Number(m[4]);
    if (h > 23 || min > 59 || sec > 59) L.fail(`${label} has a time that does not exist (use 00:00 to 23:59).`);
    if (d.getUTCFullYear() < MIN_YEAR || d.getUTCFullYear() > MAX_YEAR) L.fail(`${label} must be between the years ${MIN_YEAR} and ${MAX_YEAR}.`);
    return d.getTime() + ((h * 60 + min) * 60 + sec) * 1000;
  }

  /** The device's current wall-clock time on the same scale. */
  function nowWall() {
    const d = new Date();
    return Date.UTC(d.getFullYear(), d.getMonth(), d.getDate(), d.getHours(), d.getMinutes(), d.getSeconds());
  }

  function breakdown(fromMs, toMs) {
    const past = toMs < fromMs;
    const total = Math.floor(Math.abs(toMs - fromMs) / 1000);
    const days = Math.floor(total / 86400), h = Math.floor((total % 86400) / 3600), m = Math.floor((total % 3600) / 60), s = total % 60;
    return { past, total, days, h, m, s, weeks: Math.floor(days / 7), weekDays: days % 7 };
  }

  const plural = (n, w) => `${L.fmtSmart(n)} ${w}${n === 1 ? '' : 's'}`;
  function wallText(ms) {
    const d = new Date(ms);
    return `${L.longDate(d)}, ${String(d.getUTCHours()).padStart(2, '0')}:${String(d.getUTCMinutes()).padStart(2, '0')}` + (d.getUTCSeconds() ? ':' + String(d.getUTCSeconds()).padStart(2, '0') : '');
  }

  let tick = null;
  function scheduleTick() {
    if (typeof window === 'undefined' || !window.SmallRuntime || typeof setTimeout !== 'function') return;
    clearTimeout(tick);
    tick = setTimeout(() => window.SmallRuntime.run(), 1000 - (Date.now() % 1000) + 5);
  }

  const spec = {
    inputs: [
      { id: 'event', label: 'Counting down to', type: 'text', value: 'New Year 2027' },
      { id: 'target', label: 'Date and time', type: 'datetime-local', value: '2027-01-01T00:00' },
      { id: 'from', label: 'Count from (leave blank for now)', type: 'datetime-local', value: '', help: 'Times are read on this device\'s clock and time zone.' },
      { id: 'live', label: 'Keep ticking every second', type: 'checkbox', value: true }
    ],
    compute(v) {
      const name = String(v.event === undefined || v.event === null ? '' : v.event).trim().slice(0, 80) || 'the date';
      if (String(v.target === undefined || v.target === null ? '' : v.target).trim() === '') L.fail('Choose the date and time to count down to.');
      const to = parseDateTime(v.target, 'Date and time');
      const useNow = String(v.from === undefined || v.from === null ? '' : v.from).trim() === '';
      const from = useNow ? nowWall() : parseDateTime(v.from, 'Count from');
      const b = breakdown(from, to);
      if (useNow && v.live) scheduleTick(); else if (tick !== null) { clearTimeout(tick); tick = null; }
      const main = `${plural(b.days, 'day')} ${b.h} h ${b.m} min ${b.s} s`;
      return {
        items: [
          { label: b.total === 0 ? `${name}` : b.past ? `${name} passed` : `Time left to ${name}`, value: b.total === 0 ? 'It is now!' : b.past ? main + ' ago' : main },
          { label: 'When', value: wallText(to) },
          { label: 'Total days', value: L.fmt(b.total / 86400, 2) },
          { label: 'Total hours', value: L.fmtSmart(Math.floor(b.total / 3600)) },
          { label: 'Total minutes', value: L.fmtSmart(Math.floor(b.total / 60)) },
          { label: 'Total seconds', value: L.fmtSmart(b.total) },
          { label: 'In weeks', value: `${plural(b.weeks, 'week')} ${plural(b.weekDays, 'day')}` },
          { label: 'Counted from', value: (useNow ? 'now, ' : '') + wallText(from) }
        ],
        note: useNow ? (v.live ? 'Ticking every second while this page is open.' : 'Tick "Keep ticking" to update every second, or edit any field to refresh.') : 'Counting from the start time you entered.'
      };
    }
  };
  return { meta, spec, parseDateTime, breakdown };
});
