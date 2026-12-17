(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'eye-break-reminder-20-20-20', name: 'Eye Break Reminder (20-20-20)', tagline: 'Reminders to rest your eyes',
    features: ['The 20-20-20 rule: every 20 minutes, look at something 20 feet (about 6 metres) away for 20 seconds',
      'Tick Start: a countdown to the next break, then a 20-second "look away" countdown, with a beep at each',
      'The tab title shows the countdown, so you can see it from another tab',
      'A plan of your workday breaks (night shifts too) and how many you have taken',
      'Honest limit: it only works while this page is open; it cannot remind you once the page or browser is closed']
  };

  const mmss = s => { const x = Math.max(0, Math.ceil(s - 1e-9)); return `${Math.floor(x / 60)}:${String(x % 60).padStart(2, '0')}`; };

  function hm(value, label) {
    const m = /^(\d{1,2}):(\d{2})$/.exec(String(value || '').trim());
    if (!m || +m[1] > 23 || +m[2] > 59) L.fail(`Enter ${label} as a time like 09:00 or 17:30.`);
    return +m[1] * 60 + +m[2];
  }
  const clockText = min => { const t = ((min % 1440) + 1440) % 1440; return `${String(Math.floor(t / 60)).padStart(2, '0')}:${String(t % 60).padStart(2, '0')}`; };

  /** Break times (minutes after midnight, may pass 24:00) from start to end. */
  function plan(startMin, endMin, every) {
    const end = endMin <= startMin ? endMin + 1440 : endMin;
    const out = [];
    for (let t = startMin + every; t < end; t += every) out.push(t);
    return { times: out, length: end - startMin };
  }

  /** Where a running timer is: in a work stretch or a break, `sec` seconds after Start. */
  function stateAt(sec, everySec, breakSec) {
    const cycle = everySec + breakSec;
    const done = Math.floor(sec / cycle);
    const into = sec - done * cycle;
    return into < everySec ? { phase: 'work', left: everySec - into, breaks: done } : { phase: 'break', left: cycle - into, breaks: done };
  }

  const clock = { now: () => Date.now() };
  let startedAt = null, last = null, tick = null, audio = null, title = null;
  function scheduleTick(on) {
    if (typeof window === 'undefined' || !window.SmallRuntime || typeof setTimeout !== 'function') return;
    clearTimeout(tick);
    if (on) tick = setTimeout(() => window.SmallRuntime.run(), 500);
  }
  function setTitle(t) {
    if (typeof document === 'undefined') return;
    if (title === null) title = document.title;
    document.title = t === null ? title : t;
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
    } catch (e) { /* no sound: the countdown still shows */ }
  }

  const spec = {
    inputs: [
      { id: 'every', label: 'Break every (minutes)', type: 'number', value: '20' },
      { id: 'breakSec', label: 'Look away for (seconds)', type: 'number', value: '20' },
      { id: 'start', label: 'Workday starts', type: 'time', value: '09:00' },
      { id: 'end', label: 'Workday ends', type: 'time', value: '17:00' },
      { id: 'sound', label: 'Beep when a break starts and ends', type: 'checkbox', value: true },
      { id: 'running', label: 'Start reminders now (untick to stop)', type: 'checkbox', value: false }
    ],
    compute(v) {
      const every = L.num(v.every, 'the break interval', { min: 5, max: 120, integer: true });
      const breakSec = L.num(v.breakSec, 'the break length', { min: 10, max: 300, integer: true });
      const startMin = hm(v.start, 'the start of your workday');
      const endMin = hm(v.end, 'the end of your workday');
      if (startMin === endMin) L.fail('The workday start and end are the same time.');
      const p = plan(startMin, endMin, every);
      const planItems = [
        { label: 'Breaks in your workday', value: `${p.times.length} (${clockText(startMin)} to ${clockText(endMin)}${endMin <= startMin ? ' next day' : ''}, every ${every} min)` },
        { label: 'Total time resting your eyes', value: mmss(p.times.length * breakSec) },
        { label: 'How', value: `Every ${every} minutes, look at something about 6 metres (20 feet) away for ${breakSec} seconds, and blink.` }
      ];
      const table = { caption: 'Break times today', columns: ['#', 'Time', 'Look away for'], rows: p.times.map((t, i) => [i + 1, clockText(t), `${breakSec} s`]) };
      const note = 'Reminders work only while this page is open (a background tab is fine, though the browser may delay them by up to a minute). Nothing can remind you once the page or browser is closed. Frequent eye strain, headaches or blurred vision: see an eye doctor.';
      if (!v.running) {
        startedAt = null; last = null; scheduleTick(false); setTitle(null);
        return { items: [{ label: 'Not running', value: 'Tick "Start reminders now"' }].concat(planItems), table, note };
      }
      const now = clock.now();
      if (startedAt === null) startedAt = now;
      const sec = (now - startedAt) / 1000;
      const st = stateAt(sec, every * 60, breakSec);
      if (last !== null && last !== st.phase && v.sound) beep(st.phase === 'break' ? 880 : 520, st.phase === 'break' ? 400 : 200);
      last = st.phase;
      scheduleTick(true);
      setTitle(st.phase === 'break' ? `Look away ${mmss(st.left)}` : `Eye break in ${mmss(st.left)}`);
      const items = st.phase === 'break'
        ? [{ label: 'LOOK AWAY NOW', value: `${mmss(st.left)}  at something far away (about 6 m), and blink`, highlight: true }, { label: 'Breaks taken since Start', value: String(st.breaks) }]
        : [{ label: 'Next eye break in', value: mmss(st.left), highlight: true }, { label: 'Breaks taken since Start', value: String(st.breaks) }];
      return {
        items: items.concat([{ label: 'Running for', value: mmss(sec) }], planItems.slice(0, 1)),
        bars: [{ label: st.phase === 'break' ? 'Break' : 'Until the break', value: st.phase === 'break' ? breakSec - st.left : every * 60 - st.left, max: st.phase === 'break' ? breakSec : every * 60, display: mmss(st.left) }],
        table, note
      };
    }
  };
  return { meta, spec, plan, stateAt, clock };
});
