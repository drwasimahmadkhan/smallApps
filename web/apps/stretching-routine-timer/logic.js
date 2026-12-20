(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'stretching-routine-timer', name: 'Stretching Routine Timer', tagline: 'Guided stretches with timers',
    features: ['Four routines: desk break (neck and shoulders), morning full body, lower back, and legs after walking or running',
      'Each stretch shows how to do it; one-sided stretches run left and right in turn',
      'Tick Start: current stretch, seconds left and what comes next, with a beep at each change',
      'Change the hold time for every stretch, the time to switch, and repeat the routine',
      'The full routine with start times before you begin']
  };

  // s: seconds to hold, two: do each side
  const ROUTINES = {
    desk: { label: 'Desk break: neck and shoulders', list: [
      { name: 'Neck side tilt', s: 20, two: true, how: 'Sit tall and tilt one ear towards your shoulder. Keep both shoulders down.' },
      { name: 'Chin tuck', s: 15, how: 'Look ahead and gently slide your chin straight back, making a double chin.' },
      { name: 'Shoulder rolls', s: 20, how: 'Slowly roll both shoulders up, back and down in big circles.' },
      { name: 'Upper back stretch', s: 20, how: 'Clasp your hands in front at chest height, push them away and round your upper back.' },
      { name: 'Chest opener', s: 20, how: 'Clasp your hands behind you (or hold the chair), lift your chest and squeeze your shoulder blades.' },
      { name: 'Seated twist', s: 20, two: true, how: 'Sit tall, turn your chest to one side and hold the back of the chair.' },
      { name: 'Wrist and forearm stretch', s: 15, two: true, how: 'Arm straight in front, palm up; with the other hand gently pull the fingers down and back.' }] },
    morning: { label: 'Morning: full body', list: [
      { name: 'Overhead reach', s: 20, how: 'Stand tall, lace your fingers and reach up, pushing the palms to the ceiling.' },
      { name: 'Side bend', s: 20, two: true, how: 'Arms up, lean gently to one side without twisting forward.' },
      { name: 'Forward fold', s: 30, how: 'Bend from the hips and let your arms hang. Bend your knees as much as you need.' },
      { name: 'Standing quad stretch', s: 30, two: true, how: 'Hold a wall, bend one knee and hold the ankle behind you; knees together.' },
      { name: 'Calf stretch', s: 30, two: true, how: 'Hands on a wall, one foot back with the heel down and the leg straight; lean in.' },
      { name: 'Lunge hip stretch', s: 30, two: true, how: 'Step one foot forward into a lunge, back knee down on a cushion; push the hips forward gently.' },
      { name: 'Cat and cow', s: 30, how: 'On hands and knees, slowly round your back up, then let it sag, in time with your breath.' },
      { name: 'Child\'s pose', s: 30, how: 'Kneel, sit back towards your heels and reach your arms forward on the floor.' }] },
    back: { label: 'Lower back', list: [
      { name: 'Knee to chest', s: 30, two: true, how: 'Lie on your back and hug one knee to your chest; the other leg bent or straight.' },
      { name: 'Both knees to chest', s: 30, how: 'Lie on your back and hug both knees in; rock gently if it feels good.' },
      { name: 'Pelvic tilt', s: 30, how: 'Lie with knees bent; flatten the small of your back to the floor, then relax. Repeat slowly.' },
      { name: 'Lying twist', s: 30, two: true, how: 'Lie with knees bent, let both knees fall to one side and keep both shoulders down.' },
      { name: 'Figure-four glute stretch', s: 30, two: true, how: 'Lie with knees bent, cross one ankle over the other knee and pull the lower leg towards you.' },
      { name: 'Cat and cow', s: 30, how: 'On hands and knees, slowly round your back up, then let it sag, in time with your breath.' },
      { name: 'Child\'s pose', s: 30, how: 'Kneel, sit back towards your heels and reach your arms forward on the floor.' }] },
    legs: { label: 'Legs after walking or running', list: [
      { name: 'Calf stretch', s: 30, two: true, how: 'Hands on a wall, one foot back with the heel down and the leg straight; lean in.' },
      { name: 'Standing quad stretch', s: 30, two: true, how: 'Hold a wall, bend one knee and hold the ankle behind you; knees together.' },
      { name: 'Hamstring stretch', s: 30, two: true, how: 'Heel on a low step, leg straight; keep your back flat and lean forward from the hips.' },
      { name: 'Lunge hip stretch', s: 30, two: true, how: 'Step one foot forward into a lunge; push the hips forward gently.' },
      { name: 'Figure-four glute stretch', s: 30, two: true, how: 'Sitting or lying, cross one ankle over the other knee and lean in or pull the leg towards you.' },
      { name: 'Butterfly (inner thigh)', s: 30, how: 'Sit with the soles of your feet together and let your knees drop out to the sides.' }] }
  };

  function timeline(routine, hold, gap, rounds) {
    const out = [];
    for (let r = 1; r <= rounds; r++) {
      for (const st of routine.list) {
        const sides = st.two ? ['left', 'right'] : [''];
        for (const side of sides) {
          if (out.length && gap > 0) out.push({ kind: 'switch', name: 'Get into position', dur: gap });
          out.push({ kind: 'hold', name: st.name + (side ? ` (${side})` : ''), how: st.how, dur: hold === null ? st.s : hold, round: r });
        }
      }
    }
    let t = 0;
    for (const x of out) { x.start = t; t += x.dur; }
    return { steps: out, total: t };
  }

  const mmss = s => { const x = Math.max(0, Math.ceil(s - 1e-9)); return `${Math.floor(x / 60)}:${String(x % 60).padStart(2, '0')}`; };

  const clock = { now: () => Date.now() };
  let startedAt = null, last = null, tick = null, audio = null;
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
      o.frequency.value = freq; g.gain.value = 0.12;
      o.connect(g); g.connect(audio.destination);
      o.start(); o.stop(audio.currentTime + ms / 1000);
    } catch (e) { /* no sound: the timer still works */ }
  }

  const spec = {
    inputs: [
      { id: 'routine', label: 'Routine', type: 'select', value: 'desk', options: Object.keys(ROUTINES).map(k => ({ value: k, label: ROUTINES[k].label })) },
      { id: 'hold', label: 'Hold each stretch (seconds; blank = as listed)', type: 'number', value: '' },
      { id: 'gap', label: 'Time to switch between stretches (seconds)', type: 'number', value: '5' },
      { id: 'rounds', label: 'Times through the routine', type: 'number', value: '1' },
      { id: 'sound', label: 'Beep at each change', type: 'checkbox', value: true },
      { id: 'running', label: 'Start the routine (untick to stop)', type: 'checkbox', value: false }
    ],
    compute(v) {
      const routine = L.choice(ROUTINES, String(v.routine), 'routine');
      const holdText = String(v.hold === undefined || v.hold === null ? '' : v.hold).trim();
      const hold = holdText === '' ? null : L.num(holdText, 'the hold time', { min: 5, max: 120, integer: true });
      const gap = L.num(String(v.gap).trim() === '' ? '0' : v.gap, 'the switch time', { min: 0, max: 60, integer: true });
      const rounds = L.num(v.rounds, 'times through the routine', { min: 1, max: 5, integer: true });
      const tl = timeline(routine, hold, gap, rounds);
      const holds = tl.steps.filter(s => s.kind === 'hold');
      const holdSec = L.sum(holds.map(s => s.dur));
      const plan = [
        { label: 'Total time', value: mmss(tl.total) },
        { label: 'Stretches', value: `${routine.list.length} stretches, ${holds.length / rounds} holds counting both sides${rounds > 1 ? `, ${rounds} times through` : ''}` },
        { label: 'Time stretching', value: `${mmss(holdSec)} (plus ${mmss(tl.total - holdSec)} to switch)` }
      ];
      const table = { caption: 'Routine', columns: ['Starts at', 'Stretch', 'Hold', 'How'], rows: holds.map(s => [mmss(s.start), s.name + (rounds > 1 ? ` · round ${s.round}` : ''), `${s.dur} s`, s.how]) };
      const note = 'Stretch gently to mild tension, never pain, and do not bounce. Breathe normally. Skip any stretch that hurts, and ask a doctor or physiotherapist if you have an injury. Keep this page open while the timer runs.';
      if (!v.running) {
        startedAt = null; last = null; scheduleTick(false);
        return { items: [{ label: 'Ready', value: 'Tick "Start the routine" to begin' }].concat(plan), table, note };
      }
      const now = clock.now();
      if (startedAt === null) startedAt = now;
      const sec = (now - startedAt) / 1000;
      if (sec >= tl.total) {
        if (last !== 'done' && v.sound) { beep(660, 200); beep(990, 400); }
        last = 'done'; scheduleTick(false);
        return { items: [{ label: 'Routine complete', value: `Well done! ${mmss(tl.total)}`, highlight: true }].concat(plan.slice(1)), table, note };
      }
      let i = 0;
      while (i < tl.steps.length - 1 && tl.steps[i + 1].start <= sec) i++;
      const cur = tl.steps[i];
      const left = cur.start + cur.dur - sec;
      const upcoming = cur.kind === 'switch' ? tl.steps[i + 1] : tl.steps.slice(i + 1).find(s => s.kind === 'hold');
      if (last !== i && v.sound) beep(cur.kind === 'hold' ? 880 : 440, 200);
      last = i;
      scheduleTick(true);
      const n = holds.indexOf(cur.kind === 'hold' ? cur : upcoming) + 1;
      return {
        items: [
          { label: cur.kind === 'hold' ? `HOLD · ${n} of ${holds.length}` : 'GET INTO POSITION', value: `${mmss(left)}  ${cur.kind === 'hold' ? cur.name : upcoming.name}`, highlight: true },
          { label: 'How', value: cur.kind === 'hold' ? cur.how : upcoming.how },
          { label: 'Next', value: cur.kind === 'hold' ? (upcoming ? `${upcoming.name} (${upcoming.dur} s)` : 'Finish') : `Hold for ${upcoming.dur} s` },
          { label: 'Time left in the routine', value: mmss(tl.total - sec) }
        ],
        bars: [{ label: 'This step', value: cur.dur - left, max: cur.dur, display: `${Math.ceil(left - 1e-9)} s left` },
          { label: 'Whole routine', value: sec, max: tl.total, display: `${Math.floor(sec / tl.total * 100)}%` }],
        table, note
      };
    }
  };
  return { meta, spec, ROUTINES, timeline, clock };
});
