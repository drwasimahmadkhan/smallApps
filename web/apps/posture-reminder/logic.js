(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'posture-reminder', name: 'Posture Reminder', tagline: 'Gentle reminders to sit straight',
    features: ['A gentle posture check every so often, a different tip each time (shoulders, feet, screen height, head position...)',
      'Optional stand-up-and-move breaks, for example every hour',
      'Tick Start: countdown to the next reminder, a soft chime, and the tip shown for a minute; the tab title shows it too',
      'A plan of today\'s reminders for your working hours',
      'Honest limit: it only works while this page is open; it cannot remind you once the page or browser is closed']
  };

  const TIPS = [
    'Sit back: hips to the back of the chair, back against the backrest.',
    'Drop and relax your shoulders. Unclench your jaw.',
    'Feet flat on the floor, knees about level with your hips.',
    'Head back over your shoulders: ears above shoulders, not pushed forward.',
    'Top of the screen at about eye level, about an arm\'s length away.',
    'Elbows close to your sides and bent about 90 degrees, wrists straight.',
    'Sit tall and take one slow, deep breath.',
    'Roll your shoulders back three times, slowly.'
  ];
  const MOVE = 'Stand up, stretch and walk around for 2 to 3 minutes.';
  const SHOW_SEC = 60;

  const mmss = s => { const x = Math.max(0, Math.ceil(s - 1e-9)); return `${Math.floor(x / 60)}:${String(x % 60).padStart(2, '0')}`; };
  function hm(value, label) {
    const m = /^(\d{1,2}):(\d{2})$/.exec(String(value || '').trim());
    if (!m || +m[1] > 23 || +m[2] > 59) L.fail(`Enter ${label} as a time like 09:00 or 17:30.`);
    return +m[1] * 60 + +m[2];
  }
  const clockText = min => { const t = ((min % 1440) + 1440) % 1440; return `${String(Math.floor(t / 60)).padStart(2, '0')}:${String(t % 60).padStart(2, '0')}`; };

  /**
   * Reminder k (1, 2, ...) comes `k × every` minutes after the start. When it also
   * falls on a stand-up time (a multiple of `move` minutes), it is a stand-up break.
   * Posture tips take turns, so each one comes round in order.
   */
  function events(minutes, every, move) {
    const out = [];
    let tip = 0;
    const times = new Set();
    for (let t = every; t < minutes; t += every) times.add(t);
    if (move) for (let t = move; t < minutes; t += move) times.add(t);
    for (const t of [...times].sort((a, b) => a - b)) {
      if (move && t % move === 0) out.push({ t, kind: 'move', text: MOVE });
      else { out.push({ t, kind: 'posture', text: TIPS[tip % TIPS.length] }); tip++; }
    }
    return out;
  }

  const clock = { now: () => Date.now() };
  let startedAt = null, lastFired = null, tick = null, audio = null, title = null;
  function scheduleTick(on) {
    if (typeof window === 'undefined' || !window.SmallRuntime || typeof setTimeout !== 'function') return;
    clearTimeout(tick);
    if (on) tick = setTimeout(() => window.SmallRuntime.run(), 1000);
  }
  function setTitle(t) {
    if (typeof document === 'undefined') return;
    if (title === null) title = document.title;
    document.title = t === null ? title : t;
  }
  function chime() {
    try {
      if (typeof window === 'undefined') return;
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return;
      audio = audio || new AC();
      if (audio.state === 'suspended' && audio.resume) audio.resume();
      [523, 659].forEach((f, i) => {
        const o = audio.createOscillator(), g = audio.createGain();
        o.type = 'sine'; o.frequency.value = f; g.gain.value = 0.08;
        o.connect(g); g.connect(audio.destination);
        o.start(audio.currentTime + i * 0.25); o.stop(audio.currentTime + i * 0.25 + 0.35);
      });
    } catch (e) { /* no sound: the reminder still shows */ }
  }

  const spec = {
    inputs: [
      { id: 'every', label: 'Posture check every (minutes)', type: 'number', value: '30' },
      { id: 'move', label: 'Stand up and move every (minutes; 0 = never)', type: 'number', value: '60' },
      { id: 'start', label: 'Working hours start', type: 'time', value: '09:00' },
      { id: 'end', label: 'Working hours end', type: 'time', value: '17:00' },
      { id: 'sound', label: 'Soft chime with each reminder', type: 'checkbox', value: true },
      { id: 'running', label: 'Start reminders now (untick to stop)', type: 'checkbox', value: false }
    ],
    compute(v) {
      const every = L.num(v.every, 'the posture check interval', { min: 5, max: 240, integer: true });
      const move = L.num(String(v.move).trim() === '' ? '0' : v.move, 'the stand-up interval', { min: 0, max: 480, integer: true });
      if (move > 0 && move < 15) L.fail('Stand-up breaks less than 15 minutes apart are too many. Use 15 or more, or 0 for none.');
      const startMin = hm(v.start, 'the start of your working hours');
      const endMin = hm(v.end, 'the end of your working hours');
      if (startMin === endMin) L.fail('The start and end of your working hours are the same time.');
      const length = (endMin <= startMin ? endMin + 1440 : endMin) - startMin;
      const ev = events(length, every, move);
      const nPosture = ev.filter(e => e.kind === 'posture').length, nMove = ev.length - nPosture;
      const planItems = [
        { label: 'Reminders in your working hours', value: `${ev.length}: ${nPosture} posture check${nPosture === 1 ? '' : 's'}${move ? ` and ${nMove} stand-up break${nMove === 1 ? '' : 's'}` : ''}` },
        { label: 'Working hours', value: `${clockText(startMin)} to ${clockText(endMin)}${endMin <= startMin ? ' next day' : ''} (${L.fmtSmart(length / 60, 2)} h)` },
        { label: 'Try now', value: TIPS[0] }
      ];
      const table = { caption: 'Today\'s reminders', columns: ['Time', 'Reminder'], rows: ev.map(e => [clockText(startMin + e.t), e.text]) };
      const note = 'Reminders work only while this page is open (a background tab is fine, though the browser may delay them by up to a minute). Nothing can remind you once the page or browser is closed. Ongoing back or neck pain: see a doctor or physiotherapist.';
      if (!v.running) {
        startedAt = null; lastFired = null; scheduleTick(false); setTitle(null);
        return { items: [{ label: 'Not running', value: 'Tick "Start reminders now"' }].concat(planItems), table, note };
      }
      const now = clock.now();
      if (startedAt === null) startedAt = now;
      const sec = (now - startedAt) / 1000;
      // Reminders while running repeat for as long as the page stays open (up to 24 hours of them).
      const live = events(1441, every, move);
      const past = live.filter(e => e.t * 60 <= sec);
      const recent = past.length && sec - past[past.length - 1].t * 60 < SHOW_SEC ? past[past.length - 1] : null;
      const next = live.find(e => e.t * 60 > sec);
      if (recent && lastFired !== recent.t && v.sound) chime();
      if (recent) lastFired = recent.t;
      scheduleTick(true);
      const left = next ? next.t * 60 - sec : 0;
      setTitle(recent ? (recent.kind === 'move' ? 'Time to stand up' : 'Posture check') : `Posture check in ${mmss(left)}`);
      const head = recent
        ? { label: recent.kind === 'move' ? 'STAND UP AND MOVE' : 'POSTURE CHECK', value: recent.text, highlight: true }
        : { label: 'Next reminder in', value: `${mmss(left)}${next && next.kind === 'move' ? ' (stand-up break)' : ''}`, highlight: true };
      return {
        items: [head,
          { label: recent ? 'Next reminder in' : 'Last tip', value: recent ? mmss(left) : (past.length ? past[past.length - 1].text : 'none yet') },
          { label: 'Reminders since Start', value: `${past.length} (${past.filter(e => e.kind === 'move').length} stand-up)` },
          { label: 'Running for', value: mmss(sec) }],
        bars: next ? [{ label: 'Until the next reminder', value: next.t * 60 - left - (past.length ? past[past.length - 1].t * 60 : 0), max: next.t * 60 - (past.length ? past[past.length - 1].t * 60 : 0), display: mmss(left) }] : undefined,
        table, note
      };
    }
  };
  return { meta, spec, events, TIPS, clock };
});
