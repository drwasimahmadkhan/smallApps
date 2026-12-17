(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'pomodoro-timer',
    name: 'Pomodoro Timer',
    tagline: 'Focus and break cycles with sound and stats',
    features: ['Focus sessions with short breaks and a long break after every few sessions (25 / 5 / 15 and 4 by default)',
      'Tick Start and the timer runs live: session, minutes left, what comes next, focus sessions finished so far',
      'A beep at every change from focus to break and back, if your browser allows sound',
      'The full plan with clock times when you give a start time, and the total length',
      'A log of sessions per day with stats: last 7 days, daily average, best day and your current streak']
  };

  const two = n => String(n).padStart(2, '0');
  /** Seconds as m:ss, or h:mm:ss from an hour up (rounded up, so 0.2 s left shows 0:01). */
  function clockText(s) {
    const x = Math.max(0, Math.ceil(s - 1e-9));
    const h = Math.floor(x / 3600), m = Math.floor((x % 3600) / 60), sec = x % 60;
    return h ? `${h}:${two(m)}:${two(sec)}` : `${m}:${two(sec)}`;
  }
  const hm = min => { const h = Math.floor(min / 60), m = Math.round(min % 60); return h ? `${h} h${m ? ' ' + m + ' min' : ''}` : `${m} min`; };

  /** The plan: focus sessions with breaks between them (a long one after every `longEvery`-th session). Durations in seconds. */
  function plan(p) {
    const out = [];
    let t = 0;
    for (let i = 1; i <= p.sessions; i++) {
      out.push({ kind: 'focus', name: `Focus ${i}`, n: i, start: t, dur: p.focus * 60 }); t += p.focus * 60;
      if (i === p.sessions) break; // the plan ends with the last focus session
      const long = i % p.longEvery === 0;
      const dur = (long ? p.longBreak : p.shortBreak) * 60;
      if (dur > 0) { out.push({ kind: long ? 'long' : 'short', name: long ? 'Long break' : 'Short break', n: i, start: t, dur }); t += dur; }
    }
    return out;
  }

  /** Where the plan is `sec` seconds after starting. */
  function phaseAt(pl, sec) {
    const last = pl[pl.length - 1];
    const total = last.start + last.dur;
    if (sec >= total) return { done: true, total, focusDone: pl.filter(x => x.kind === 'focus').length };
    let i = 0;
    while (i < pl.length - 1 && pl[i + 1].start <= sec) i++;
    const focusDone = pl.slice(0, i).filter(x => x.kind === 'focus').length;
    const focusSec = pl.slice(0, i).filter(x => x.kind === 'focus').reduce((a, x) => a + x.dur, 0) + (pl[i].kind === 'focus' ? sec - pl[i].start : 0);
    return { done: false, i, left: pl[i].start + pl[i].dur - sec, total, focusDone, focusSec };
  }

  function parseClock(s, label) {
    const t = String(s === undefined || s === null ? '' : s).trim();
    if (!t) return null;
    const m = /^(\d{1,2}):(\d{2})$/.exec(t);
    if (!m || +m[1] > 23 || +m[2] > 59) L.fail(`Enter ${label} as a 24-hour time like 09:00 or 14:30.`);
    return +m[1] * 60 + +m[2];
  }
  const dayClock = min => { const d = Math.floor(min / 1440); const x = ((min % 1440) + 1440) % 1440; return `${two(Math.floor(x / 60))}:${two(x % 60)}${d > 0 ? ' (next day)' : ''}`; };

  /** Stats from the log rows of { date, sessions } relative to `today` (a UTC date). */
  function logStats(rows, today) {
    const seen = new Map();
    const days = [];
    rows.forEach((r, i) => {
      const ds = String(r.date === undefined || r.date === null ? '' : r.date).trim();
      const ss = String(r.sessions === undefined || r.sessions === null ? '' : r.sessions).trim();
      if (!ds && !ss) return; // blank row
      if (!ds) L.fail(`Log row ${i + 1}: enter the date.`);
      const d = L.parseDate(ds, `log row ${i + 1} date`, { minYear: 2000, maxYear: 2100 });
      if (L.daysBetween(today, d) > 0) L.fail(`Log row ${i + 1}: ${ds} is after today.`);
      const n = L.num(ss, `log row ${i + 1} sessions`, { min: 0, max: 50, integer: true });
      if (seen.has(ds)) L.fail(`Log row ${i + 1}: ${ds} is already on row ${seen.get(ds)}. Put the day's total on one row.`);
      seen.set(ds, i + 1);
      days.push({ ds, d, n });
    });
    if (!days.length) return null;
    const total = L.sum(days.map(x => x.n));
    const week = L.sum(days.filter(x => L.daysBetween(x.d, today) < 7).map(x => x.n));
    const best = days.reduce((a, x) => (x.n > a.n || (x.n === a.n && x.d > a.d) ? x : a));
    const done = new Set(days.filter(x => x.n > 0).map(x => x.ds));
    // Streak: consecutive days with at least one session, ending today (or yesterday if today has none yet).
    let cur = done.has(L.formatDate(today)) ? today : L.addDays(today, -1);
    let streak = 0;
    while (done.has(L.formatDate(cur))) { streak++; cur = L.addDays(cur, -1); }
    return { total, week, best, streak, days: days.length, avg: total / days.length, sorted: days.slice().sort((a, b) => b.d - a.d) };
  }

  // Live state of this page only.
  const clock = { now: () => Date.now() };
  let startedAt = null, lastPhase = null, tick = null, audio = null;
  function scheduleTick(on) {
    if (typeof window === 'undefined' || !window.SmallRuntime || typeof setTimeout !== 'function') return;
    clearTimeout(tick);
    if (on) tick = setTimeout(() => window.SmallRuntime.run(), 500);
  }
  function beep(freq, ms) {
    try {
      if (typeof window === 'undefined') return;
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return;
      audio = audio || new AC();
      if (audio.state === 'suspended' && audio.resume) audio.resume();
      const o = audio.createOscillator(), g = audio.createGain();
      o.frequency.value = freq; g.gain.value = 0.15;
      o.connect(g); g.connect(audio.destination);
      o.start(); o.stop(audio.currentTime + ms / 1000);
    } catch (e) { /* no sound available: the timer still works */ }
  }

  const spec = {
    inputs: [
      { id: 'focus', label: 'Focus session (minutes)', type: 'number', value: '25' },
      { id: 'shortBreak', label: 'Short break (minutes)', type: 'number', value: '5' },
      { id: 'longBreak', label: 'Long break (minutes)', type: 'number', value: '15' },
      { id: 'longEvery', label: 'Long break after every … focus sessions', type: 'number', value: '4' },
      { id: 'sessions', label: 'Focus sessions in this plan', type: 'number', value: '4' },
      { id: 'startAt', label: 'Start time for the plan (optional, 24-hour)', type: 'text', value: '', placeholder: '09:00' },
      { id: 'beep', label: 'Beep when a session or break ends', type: 'checkbox', value: true },
      { id: 'running', label: 'Start the timer (untick to stop and reset)', type: 'checkbox', value: false },
      { id: 'log', label: 'Your log: focus sessions finished per day', type: 'rows', rowName: 'day', columns: [
        { id: 'date', label: 'Date', type: 'date' },
        { id: 'sessions', label: 'Sessions finished', type: 'number', placeholder: '4' }], value: [] },
      { id: 'today', label: 'Today for the stats (leave blank to use this device\'s date)', type: 'date', value: '' }
    ],
    compute(v) {
      const n = (x, label, o) => L.num(x, label, Object.assign({ integer: true }, o));
      const p = {
        focus: n(v.focus, 'Focus session', { min: 1, max: 180 }), shortBreak: n(v.shortBreak, 'Short break', { min: 0, max: 60 }),
        longBreak: n(v.longBreak, 'Long break', { min: 0, max: 120 }), longEvery: n(v.longEvery, 'Long break after every', { min: 1, max: 12 }),
        sessions: n(v.sessions, 'Focus sessions in this plan', { min: 1, max: 24 })
      };
      const start = parseClock(v.startAt, 'the start time');
      const today = L.parseDate(String(v.today === undefined || v.today === null ? '' : v.today).trim() || L.todayISO(), 'Today', { minYear: 2000, maxYear: 2100 });
      const rows = Array.isArray(v.log) ? v.log : [];
      if (rows.length > 3660) L.fail('Keep the log under 3,660 days.');
      const st = logStats(rows, today);
      const pl = plan(p);
      const total = pl[pl.length - 1].start + pl[pl.length - 1].dur;
      if (total > 16 * 3600) L.fail(`This plan would last ${clockText(total)}, over 16 hours: use fewer sessions or shorter breaks.`);
      const focusMin = p.focus * p.sessions;
      const table = { caption: 'Plan', columns: ['#', 'Session', 'Starts', 'Length'],
        rows: pl.map((x, i) => [i + 1, x.name, start === null ? '+' + clockText(x.start) : dayClock(start + x.start / 60), `${x.dur / 60} min`]) };
      const planItems = [
        { label: 'Plan length', value: clockText(total) + (start === null ? '' : ` (${dayClock(start)} to ${dayClock(start + total / 60)})`) },
        { label: 'Focus time', value: `${hm(focusMin)} in ${p.sessions} session${p.sessions === 1 ? '' : 's'}` },
        { label: 'Break time', value: hm(total / 60 - focusMin) }
      ];
      const statItems = st ? [
        { label: 'Last 7 days', value: `${st.week} session${st.week === 1 ? '' : 's'} (${hm(st.week * p.focus)} at ${p.focus} min each)` },
        { label: 'Daily average (days logged)', value: `${L.fmtSmart(st.avg, 1)} sessions over ${st.days} day${st.days === 1 ? '' : 's'}` },
        { label: 'Best day', value: `${st.best.n} sessions on ${L.formatDate(st.best.d)}` },
        { label: 'Current streak', value: `${st.streak} day${st.streak === 1 ? '' : 's'} in a row` },
        { label: 'All logged', value: `${st.total} sessions (${hm(st.total * p.focus)})` }
      ] : [{ label: 'Stats', value: 'Add a row to your log after each day to see your stats' }];
      const note = 'Keep this page open and in front: browsers slow timers in background tabs, and the page cannot ring when it is closed. Reloading stops the timer. Your log is saved in this browser only.';
      if (!v.running) {
        startedAt = null; lastPhase = null; scheduleTick(false);
        return { items: [{ label: 'Ready', value: 'Tick "Start the timer" to begin' }].concat(planItems, statItems), table, note };
      }
      const now = clock.now();
      if (startedAt === null) startedAt = now;
      const at = phaseAt(pl, (now - startedAt) / 1000);
      if (at.done) {
        if (lastPhase !== 'done' && v.beep) { beep(880, 200); beep(1320, 500); }
        lastPhase = 'done'; scheduleTick(false);
        return { items: [{ label: 'Plan complete', value: `${p.sessions} focus session${p.sessions === 1 ? '' : 's'} done: add ${p.sessions} to today's log`, highlight: true }].concat(planItems.slice(0, 2), statItems), table, note };
      }
      const cur = pl[at.i], next = pl[at.i + 1];
      if (lastPhase !== null && lastPhase !== at.i && v.beep) beep(cur.kind === 'focus' ? 880 : 520, 400);
      lastPhase = at.i;
      scheduleTick(true);
      const label = cur.kind === 'focus' ? `FOCUS · session ${cur.n} of ${p.sessions}` : cur.kind === 'long' ? 'LONG BREAK' : 'SHORT BREAK';
      return {
        items: [
          { label, value: clockText(at.left), highlight: true },
          { label: 'Next', value: next ? `${next.name} (${next.dur / 60} min)` : 'Finish' },
          { label: 'Focus sessions finished', value: `${at.focusDone} of ${p.sessions}` },
          { label: 'Focused so far', value: clockText(at.focusSec) },
          { label: 'Time left in the plan', value: clockText(total - (now - startedAt) / 1000) }
        ].concat(statItems),
        bars: [{ label: 'This session', value: cur.dur - at.left, max: cur.dur, display: `${clockText(at.left)} left` },
          { label: 'Whole plan', value: (now - startedAt) / 1000, max: total, display: `${Math.floor((now - startedAt) / 1000 / total * 100)}%` }],
        table, note
      };
    }
  };
  return { meta, spec, plan, phaseAt, logStats, clockText, clock };
});
