(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'workout-timer-hiit',
    name: 'Workout Timer (HIIT)',
    tagline: 'Interval timer with rounds and rest',
    features: ['Work and rest intervals, rounds, sets with a longer rest between them, a get-ready countdown and a cool-down', 'Name your exercises and they rotate round by round (jumping jacks, squats, push-ups...)',
      'Tick Start and the timer runs live: current interval, seconds left, round and set, what comes next', 'A short beep at every change, if your browser allows sound',
      'The full schedule with start times and the total workout length before you begin']
  };

  /** The list of intervals for a plan. */
  function timeline(p) {
    const out = [];
    if (p.prep > 0) out.push({ kind: 'prep', name: 'Get ready', dur: p.prep, round: 0, set: 0 });
    let n = 0;
    for (let s = 1; s <= p.sets; s++) {
      for (let r = 1; r <= p.rounds; r++) {
        const ex = p.exercises.length ? p.exercises[n % p.exercises.length] : 'Work';
        n++;
        out.push({ kind: 'work', name: ex, dur: p.work, round: r, set: s });
        if (r < p.rounds && p.rest > 0) out.push({ kind: 'rest', name: 'Rest', dur: p.rest, round: r, set: s });
      }
      if (s < p.sets && p.setRest > 0) out.push({ kind: 'setrest', name: 'Rest between sets', dur: p.setRest, round: p.rounds, set: s });
    }
    if (p.cool > 0) out.push({ kind: 'cool', name: 'Cool down', dur: p.cool, round: 0, set: 0 });
    let t = 0;
    for (const x of out) { x.start = t; t += x.dur; }
    return out;
  }

  /** Where the workout is at `sec` seconds after starting. */
  function phaseAt(tl, sec) {
    const total = tl.length ? tl[tl.length - 1].start + tl[tl.length - 1].dur : 0;
    if (sec >= total) return { done: true, total };
    let i = 0;
    while (i < tl.length - 1 && tl[i + 1].start <= sec) i++;
    return { done: false, i, left: tl[i].start + tl[i].dur - sec, total };
  }

  const mmss = s => { const x = Math.max(0, Math.ceil(s - 1e-9)); return `${Math.floor(x / 60)}:${String(x % 60).padStart(2, '0')}`; };

  // Live state of this page only.
  const clock = { now: () => Date.now() };
  let startedAt = null, lastPhase = null, tick = null, audio = null;
  function scheduleTick(on) {
    if (typeof window === 'undefined' || !window.SmallRuntime || typeof setTimeout !== 'function') return;
    clearTimeout(tick);
    if (on) tick = setTimeout(() => window.SmallRuntime.run(), 250);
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
      { id: 'work', label: 'Work (seconds)', type: 'number', value: '40' },
      { id: 'rest', label: 'Rest (seconds)', type: 'number', value: '20' },
      { id: 'rounds', label: 'Rounds per set', type: 'number', value: '8' },
      { id: 'sets', label: 'Sets', type: 'number', value: '1' },
      { id: 'setRest', label: 'Rest between sets (seconds)', type: 'number', value: '60' },
      { id: 'prep', label: 'Get ready (seconds)', type: 'number', value: '10' },
      { id: 'cool', label: 'Cool down (seconds)', type: 'number', value: '0' },
      { id: 'exercises', label: 'Exercises in turn (optional, comma separated)', type: 'text', value: 'Jumping jacks, Squats, Push-ups, Mountain climbers', wide: true },
      { id: 'beep', label: 'Beep at each change', type: 'checkbox', value: true },
      { id: 'running', label: 'Start the timer (untick to stop and reset)', type: 'checkbox', value: false }
    ],
    compute(v) {
      const n = (x, label, o) => L.num(x, label, Object.assign({ integer: true }, o));
      const p = {
        work: n(v.work, 'Work', { min: 1, max: 3600 }), rest: n(v.rest, 'Rest', { min: 0, max: 3600 }),
        rounds: n(v.rounds, 'Rounds per set', { min: 1, max: 100 }), sets: n(v.sets, 'Sets', { min: 1, max: 20 }),
        setRest: n(v.setRest, 'Rest between sets', { min: 0, max: 3600 }), prep: n(v.prep, 'Get ready', { min: 0, max: 600 }), cool: n(v.cool, 'Cool down', { min: 0, max: 3600 }),
        exercises: String(v.exercises || '').split(',').map(s => s.trim()).filter(Boolean).map(s => s.slice(0, 40))
      };
      if (p.exercises.length > 50) L.fail('At most 50 exercises.');
      const tl = timeline(p);
      const total = tl[tl.length - 1].start + tl[tl.length - 1].dur;
      if (total > 4 * 3600) L.fail(`This workout would last ${mmss(total)} (over 4 hours): use fewer rounds or shorter intervals.`);
      const workSec = p.work * p.rounds * p.sets;
      const plan = [
        { label: 'Total time', value: mmss(total) },
        { label: 'Work time', value: `${mmss(workSec)} (${p.rounds * p.sets} intervals of ${p.work} s)` },
        { label: 'Rest time', value: mmss(total - workSec - p.prep - p.cool) }
      ];
      const table = { caption: 'Schedule', columns: ['#', 'Interval', 'Round', 'Starts at', 'Length'],
        rows: tl.map((x, i) => [i + 1, x.name, x.kind === 'work' || x.kind === 'rest' ? `${x.round}/${p.rounds}${p.sets > 1 ? ` · set ${x.set}/${p.sets}` : ''}` : '', mmss(x.start), `${x.dur} s`]) };
      if (!v.running) {
        startedAt = null; lastPhase = null; scheduleTick(false);
        return { items: [{ label: 'Ready', value: 'Tick "Start the timer" to begin' }].concat(plan), table };
      }
      const now = clock.now();
      if (startedAt === null) startedAt = now;
      const at = phaseAt(tl, (now - startedAt) / 1000);
      if (at.done) {
        if (lastPhase !== 'done' && v.beep) { beep(880, 200); beep(1320, 500); }
        lastPhase = 'done'; scheduleTick(false);
        return { items: [{ label: 'Workout complete', value: `Well done! ${mmss(total)}`, highlight: true }].concat(plan.slice(1), [{ label: 'Again?', value: 'Untick and tick Start' }]), table };
      }
      const cur = tl[at.i], next = tl[at.i + 1];
      if (lastPhase !== at.i && v.beep) beep(cur.kind === 'work' ? 880 : 440, cur.kind === 'work' ? 300 : 200);
      lastPhase = at.i;
      scheduleTick(true);
      const where = cur.kind === 'work' || cur.kind === 'rest' ? ` · round ${cur.round} of ${p.rounds}${p.sets > 1 ? `, set ${cur.set} of ${p.sets}` : ''}` : '';
      const label = { prep: 'GET READY', work: 'WORK', rest: 'REST', setrest: 'REST', cool: 'COOL DOWN' }[cur.kind];
      return {
        items: [
          { label: `${label}${where}`, value: `${mmss(at.left)}  ${cur.kind === 'work' ? cur.name : ''}`.trim(), highlight: true },
          { label: 'Next', value: next ? `${next.name} (${next.dur} s)` : 'Finish' },
          { label: 'Time left in the workout', value: mmss(total - (now - startedAt) / 1000) },
          { label: 'Total time', value: mmss(total) }
        ],
        bars: [{ label: 'This interval', value: cur.dur - at.left, max: cur.dur, display: `${mmss(at.left)} left` }, { label: 'Whole workout', value: (now - startedAt) / 1000, max: total, display: `${Math.floor((now - startedAt) / 1000 / total * 100)}%` }],
        table,
        note: 'Keep this page open and in front: browsers slow down timers in background tabs. Reloading the page stops the timer.'
      };
    }
  };
  return { meta, spec, timeline, phaseAt, clock };
});
