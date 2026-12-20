(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'stopwatch-with-laps',
    name: 'Stopwatch with Laps',
    tagline: 'Precise stopwatch with lap times',
    features: ['Start, pause and resume; time shown to the hundredth of a second',
      'Lap times taken at the moment you click, from the browser\'s steady clock (not the wall clock, which can jump)',
      'Each lap and the running total; fastest, slowest and average lap marked',
      'Optional target lap time: laps slower than it are flagged',
      'Copy or download the laps as CSV for a spreadsheet']
  };

  // ---- the stopwatch itself (pure, so it can be tested with a fake clock) ----
  function create() { return { running: false, base: 0, since: 0, laps: [] }; }
  const elapsed = (s, t) => s.base + (s.running ? t - s.since : 0);
  function start(s, t) { if (!s.running) { s.running = true; s.since = t; } }
  function pause(s, t) { if (s.running) { s.base += t - s.since; s.running = false; } }
  /** Records a lap at time t (only while running). Laps are kept as totals in whole hundredths. */
  function lap(s, t) { if (s.running) s.laps.push(Math.floor(elapsed(s, t) / 10)); }
  function clear(s, t) { s.base = 0; s.since = t; s.laps = []; }

  const two = n => String(n).padStart(2, '0');
  /** Hundredths of a second as m:ss.cc, or h:mm:ss.cc from an hour. */
  function show(cs) {
    const h = Math.floor(cs / 360000), m = Math.floor((cs % 360000) / 6000), sec = Math.floor((cs % 6000) / 100), c = cs % 100;
    return (h ? `${h}:${two(m)}` : String(m)) + `:${two(sec)}.${two(c)}`;
  }

  /** Lap rows from lap totals (hundredths): lap times are differences of totals, so they add up to the total shown. */
  function lapTable(laps) {
    return laps.map((tot, i) => ({ n: i + 1, lap: tot - (i ? laps[i - 1] : 0), total: tot }));
  }

  // ---- live page state ----
  const clock = { now: () => (typeof performance !== 'undefined' && performance.now ? performance.now() : Date.now()) };
  let sw = create();
  let seen = null;
  const stamps = {};
  // Note the exact moment a control is clicked, so a lap is not late by the page's redraw delay.
  if (typeof document !== 'undefined' && document.addEventListener) {
    document.addEventListener('change', e => {
      const id = e.target && e.target.id;
      if (id === 'f_running' || id === 'f_lap' || id === 'f_clear') stamps[id.slice(2)] = clock.now();
    }, true);
  }
  function when(name, now) {
    const t = stamps[name];
    delete stamps[name];
    return typeof t === 'number' && t <= now && now - t < 5000 ? t : now;
  }
  let tick = null;
  function scheduleTick(on) {
    if (typeof window === 'undefined' || !window.SmallRuntime || typeof setTimeout !== 'function') return;
    clearTimeout(tick);
    if (on) tick = setTimeout(() => window.SmallRuntime.run(), 100);
  }

  const spec = {
    inputs: [
      { id: 'running', label: 'Running (tick to start or resume, untick to pause)', type: 'checkbox', value: false },
      { id: 'lap', label: 'Lap (tick or untick to record a lap while running)', type: 'checkbox', value: false },
      { id: 'clear', label: 'Reset to zero (tick or untick: clears the time and laps)', type: 'checkbox', value: false },
      { id: 'target', label: 'Target lap time in seconds (optional)', type: 'number', value: '', placeholder: '90' }
    ],
    compute(v) {
      const tRaw = String(v.target === undefined || v.target === null ? '' : v.target).trim();
      const target = tRaw ? Math.round(L.num(tRaw, 'The target lap time', { min: 0.01, max: 86400 }) * 100) : null;
      const now = clock.now();
      const cur = { running: !!v.running, lap: !!v.lap, clear: !!v.clear };
      if (seen === null) seen = { lap: cur.lap, clear: cur.clear }; // values restored on load are not presses
      if (cur.clear !== seen.clear) { seen.clear = cur.clear; clear(sw, when('clear', now)); }
      if (cur.running && !sw.running) start(sw, when('running', now));
      else if (!cur.running && sw.running) pause(sw, when('running', now));
      if (cur.lap !== seen.lap) { seen.lap = cur.lap; lap(sw, when('lap', now)); }
      const total = Math.floor(elapsed(sw, now) / 10);
      scheduleTick(sw.running);
      const rows = lapTable(sw.laps);
      const items = [{ label: sw.running ? 'Running' : total ? 'Paused' : 'Ready', value: show(total), highlight: true },
        { label: 'Laps', value: String(rows.length) }];
      const result = { items, note: 'Keep this page open: reloading it stops the stopwatch and clears the laps. Times come from this device\'s clock, to the hundredth of a second.' };
      if (!rows.length) {
        items.push({ label: 'Fastest lap', value: '—' }, { label: 'Average lap', value: '—' });
        return result;
      }
      const fast = rows.reduce((a, r) => (r.lap < a.lap ? r : a)), slow = rows.reduce((a, r) => (r.lap > a.lap ? r : a));
      const avg = Math.round(rows[rows.length - 1].total / rows.length);
      items.push({ label: 'Fastest lap', value: `${show(fast.lap)} (lap ${fast.n})` },
        { label: 'Slowest lap', value: `${show(slow.lap)} (lap ${slow.n})` },
        { label: 'Average lap', value: show(avg) });
      if (target !== null) items.push({ label: `Laps over the target of ${show(target)}`, value: String(rows.filter(r => r.lap > target).length) });
      const mark = r => [rows.length > 1 && r === fast ? 'fastest' : '', rows.length > 1 && r === slow ? 'slowest' : '', target !== null && r.lap > target ? `+${show(r.lap - target)} over target` : ''].filter(Boolean).join(', ');
      result.table = { caption: 'Laps (newest first)', columns: ['Lap', 'Lap time', 'Total', 'Note'], rows: rows.slice().reverse().map(r => [r.n, show(r.lap), show(r.total), mark(r)]) };
      result.text = 'Lap,Lap time,Total\n' + rows.map(r => `${r.n},${show(r.lap)},${show(r.total)}`).join('\n');
      result.filename = 'laps.csv';
      result.mime = 'text/csv';
      return result;
    }
  };
  /** For tests: start again from a fresh stopwatch. */
  function resetForTest() { sw = create(); seen = null; }
  return { meta, spec, create, start, pause, lap, clear, elapsed, show, lapTable, clock, resetForTest };
});
