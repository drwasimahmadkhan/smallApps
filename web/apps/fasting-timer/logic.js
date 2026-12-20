(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'fasting-timer', name: 'Fasting Timer', tagline: 'Intermittent fasting windows and progress',
    features: ['Plans 12:12, 14:10, 16:8, 18:6, 20:4 and one meal a day (23:1), or your own number of fasting hours',
      'Enter when you last ate: see when the fast ends, when the eating window closes, time done and time to go',
      'A live countdown and progress bar while the page is open',
      'The same daily schedule for the next 7 days',
      'Kept in this browser only; nothing is uploaded']
  };

  const PLANS = {
    '12': { label: '12:12 (fast 12 h, eat within 12 h)', fast: 12 },
    '14': { label: '14:10', fast: 14 },
    '16': { label: '16:8 (most common)', fast: 16 },
    '18': { label: '18:6', fast: 18 },
    '20': { label: '20:4', fast: 20 },
    '23': { label: 'One meal a day (23:1)', fast: 23 },
    custom: { label: 'My own fasting hours (below)', fast: null }
  };
  const H = 3600000;

  /** "2026-12-16T20:00" -> ms, reading the wall-clock time as UTC so no time zone shifts it. */
  function parseLocal(value, label) {
    const m = /^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})(?::\d{2}(?:\.\d+)?)?$/.exec(String(value || '').trim());
    if (!m) L.fail(`Enter ${label} as a date and time, like 2026-12-16 20:00.`);
    const day = L.parseDate(`${m[1]}-${m[2]}-${m[3]}`, label, { minYear: 2000, maxYear: 2200 });
    if (+m[4] > 23 || +m[5] > 59) L.fail(`${L.sentence(label)} has an impossible time of day.`);
    return day.getTime() + (+m[4] * 60 + +m[5]) * 60000;
  }
  const pad = n => String(n).padStart(2, '0');
  const at = ms => { const d = new Date(ms); return `${L.WEEKDAYS[d.getUTCDay()].slice(0, 3)} ${d.getUTCDate()} ${L.MONTHS[d.getUTCMonth()].slice(0, 3)}, ${pad(d.getUTCHours())}:${pad(d.getUTCMinutes())}`; };
  const hhmm = ms => { const d = new Date(ms); return `${pad(d.getUTCHours())}:${pad(d.getUTCMinutes())}`; };
  /** Duration as H:MM:SS (hours can pass 24). */
  const dur = ms => { const s = Math.max(0, Math.floor(ms / 1000 + 1e-9)); return `${Math.floor(s / 3600)}:${pad(Math.floor(s / 60) % 60)}:${pad(s % 60)}`; };

  /** Wall-clock "now" as ms in the same UTC-as-local form. */
  const clock = { now: () => Date.now() - new Date().getTimezoneOffset() * 60000 };
  function lastEightPm() {
    const n = clock.now();
    const today8 = Math.floor(n / (24 * H)) * 24 * H + 20 * H;
    const t = today8 <= n ? today8 : today8 - 24 * H;
    const d = new Date(t);
    return `${L.formatDate(d)}T${pad(d.getUTCHours())}:${pad(d.getUTCMinutes())}`;
  }

  let tick = null;
  function scheduleTick(on) {
    if (typeof window === 'undefined' || !window.SmallRuntime || typeof setTimeout !== 'function') return;
    clearTimeout(tick);
    if (on) tick = setTimeout(() => window.SmallRuntime.run(), 1000);
  }

  const spec = {
    inputs: [
      { id: 'plan', label: 'Plan', type: 'select', value: '16', options: Object.keys(PLANS).map(k => ({ value: k, label: PLANS[k].label })) },
      { id: 'hours', label: 'My own fasting hours', type: 'number', value: '15', help: 'Used when the plan is "My own fasting hours".' },
      { id: 'start', label: 'Fast started (last meal finished)', type: 'datetime-local', value: lastEightPm },
      { id: 'live', label: 'Live countdown (updates every second while this page is open)', type: 'checkbox', value: true }
    ],
    compute(v) {
      const p = L.choice(PLANS, String(v.plan), 'plan');
      const fastH = p.fast !== null ? p.fast : L.num(v.hours, 'your fasting hours', { min: 1, max: 72 });
      const start = parseLocal(v.start, 'the start of the fast');
      const now = clock.now();
      if (start - now > 7 * 24 * H) L.fail('The fast starts more than 7 days from now. Enter when your fast starts or started.');
      if (now - start > 30 * 24 * H) L.fail('That start is more than 30 days ago. Enter when your current fast started.');
      const end = start + fastH * H;
      const eatH = fastH < 24 ? 24 - fastH : 0;
      const close = end + eatH * H;
      const done = Math.min(Math.max(now - start, 0), end - start);
      let status, main;
      if (now < start) {
        status = 'Not started yet';
        main = { label: 'Fast starts in', value: dur(start - now), highlight: true };
      } else if (now < end) {
        status = 'Fasting';
        main = { label: `FASTING · ${dur(now - start)} done`, value: `${dur(end - now)} to go`, highlight: true };
      } else if (now < close) {
        status = 'Eating window';
        main = { label: 'FAST COMPLETE · eating window open', value: `closes in ${dur(close - now)} (at ${hhmm(close)})`, highlight: true };
      } else {
        status = 'Finished';
        main = { label: `${L.fmtSmart(fastH, 2)}-hour fast complete`, value: eatH ? `the eating window closed at ${at(close)}` : `ended at ${at(end)}`, highlight: true };
      }
      const live = v.live && (status === 'Fasting' || status === 'Not started yet' || status === 'Eating window');
      scheduleTick(!!live);
      const items = [main,
        { label: 'Fast ends (eating window opens)', value: at(end) },
        { label: eatH ? `Eating window (${L.fmtSmart(eatH, 2)} h) closes` : 'Eating window', value: eatH ? at(close) : 'none: this fast is 24 hours or longer' },
        { label: 'Fast started', value: at(start) }];
      const out = {
        items,
        bars: [{ label: 'Fast progress', value: done, max: end - start, display: `${L.fmt(done / (end - start) * 100, 1)}%` }],
        note: 'Times are your own clock time. Not advice for everyone: if you are pregnant, breastfeeding, diabetic, on medicines, underweight or have had an eating disorder, talk to a doctor before fasting. Drink water while you fast.'
      };
      if (eatH) {
        out.table = { caption: 'Same plan every day', columns: ['Fast from', 'Eat from', 'Stop eating at'],
          rows: Array.from({ length: 7 }, (_, i) => { const s = start + i * 24 * H; return [at(s), at(s + fastH * H), at(s + 24 * H)]; }) };
      }
      return out;
    }
  };
  return { meta, spec, parseLocal, dur, clock };
});
