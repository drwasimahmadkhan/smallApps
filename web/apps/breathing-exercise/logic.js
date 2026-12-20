(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'breathing-exercise', name: 'Breathing Exercise', tagline: 'Box and 4-7-8 breathing guide',
    features: ['Box breathing (4-4-4-4), 4-7-8 breathing, equal 5-5 breathing, longer out-breath 4-6, or your own counts',
      'Tick Start and follow along: breathe in, hold, breathe out, with seconds left and a bar that fills',
      'A soft tone at each change (if your browser allows sound), so you can close your eyes',
      'Choose how many breaths; see the total time before you begin']
  };

  const PATTERNS = {
    box: { label: 'Box breathing 4-4-4-4', counts: [4, 4, 4, 4] },
    '478': { label: '4-7-8 breathing', counts: [4, 7, 8] },
    equal: { label: 'Equal breathing 5-5', counts: [5, 0, 5] },
    long: { label: 'Longer out-breath 4-6', counts: [4, 0, 6] },
    custom: { label: 'My own counts (below)', counts: null }
  };
  const NAMES = ['Breathe in', 'Hold', 'Breathe out', 'Hold'];

  /** "4-7-8" or "4 4 4 4" -> [in, hold, out, hold2]. */
  function parseCounts(text) {
    const parts = String(text || '').trim().split(/[\s,\-–/]+/).filter(Boolean);
    if (parts.length < 2 || parts.length > 4) L.fail('Write your own counts as 2 to 4 numbers of seconds: in-out (5-5), in-hold-out (4-7-8) or in-hold-out-hold (4-4-4-4).');
    const n = parts.map((p, i) => L.num(p, `count ${i + 1} of your own pattern`, { min: 0, max: 20, integer: true }));
    const c = n.length === 2 ? [n[0], 0, n[1], 0] : n.concat([0, 0]).slice(0, 4);
    if (c[0] < 1 || c[2] < 1) L.fail('Breathing in and breathing out must each last at least 1 second.');
    return c;
  }

  function timeline(counts, cycles) {
    const out = [];
    let t = 0;
    for (let c = 1; c <= cycles; c++) counts.forEach((d, i) => { if (d > 0) { out.push({ name: NAMES[i], dur: d, cycle: c, start: t }); t += d; } });
    return { steps: out, total: t };
  }

  const mmss = s => { const x = Math.max(0, Math.ceil(s - 1e-9)); return `${Math.floor(x / 60)}:${String(x % 60).padStart(2, '0')}`; };

  const clock = { now: () => Date.now() };
  let startedAt = null, last = null, tick = null, audio = null;
  function scheduleTick(on) {
    if (typeof window === 'undefined' || !window.SmallRuntime || typeof setTimeout !== 'function') return;
    clearTimeout(tick);
    if (on) tick = setTimeout(() => window.SmallRuntime.run(), 200);
  }
  function tone(freq, ms) {
    try {
      if (typeof window === 'undefined') return;
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return;
      audio = audio || new AC();
      if (audio.state === 'suspended' && audio.resume) audio.resume();
      const o = audio.createOscillator(), g = audio.createGain();
      o.type = 'sine'; o.frequency.value = freq; g.gain.value = 0.08;
      o.connect(g); g.connect(audio.destination);
      o.start(); o.stop(audio.currentTime + ms / 1000);
    } catch (e) { /* no sound: the guide still works */ }
  }

  const spec = {
    inputs: [
      { id: 'pattern', label: 'Pattern', type: 'select', value: 'box', options: Object.keys(PATTERNS).map(k => ({ value: k, label: PATTERNS[k].label })) },
      { id: 'cycles', label: 'Number of breaths (cycles)', type: 'number', value: '6' },
      { id: 'custom', label: 'My own counts in seconds (in-hold-out-hold)', type: 'text', value: '4-2-6-0', help: 'Used when the pattern is "My own counts".' },
      { id: 'sound', label: 'Soft tone at each change', type: 'checkbox', value: true },
      { id: 'running', label: 'Start (untick to stop)', type: 'checkbox', value: false }
    ],
    compute(v) {
      const p = L.choice(PATTERNS, String(v.pattern), 'breathing pattern');
      const counts = p.counts ? p.counts.concat([0]).slice(0, 4) : parseCounts(v.custom);
      const cycles = L.num(v.cycles, 'the number of breaths', { min: 1, max: 100, integer: true });
      const tl = timeline(counts, cycles);
      if (tl.total > 3600) L.fail(`That would take ${mmss(tl.total)}, over an hour. Use fewer breaths.`);
      const cycleLen = L.sum(counts);
      const plan = [
        { label: 'One breath', value: counts.map((d, i) => d > 0 ? `${NAMES[i].toLowerCase()} ${d} s` : '').filter(Boolean).join(', ') + ` (${cycleLen} s)` },
        { label: 'Total time', value: `${mmss(tl.total)} for ${cycles} breath${cycles === 1 ? '' : 's'}` },
        { label: 'Breaths per minute', value: L.fmtSmart(60 / cycleLen, 1) }
      ];
      const table = { caption: 'One breath', columns: ['Step', 'Seconds'], rows: counts.map((d, i) => [NAMES[i], d]).filter(r => r[1] > 0) };
      const note = (v.pattern === '478' ? 'For 4-7-8, beginners often start with about 4 breaths. ' : '') + 'Breathe gently through your nose if you can. Stop and breathe normally if you feel dizzy or short of breath. Keep this page open: timers slow down in background tabs.';
      if (!v.running) {
        startedAt = null; last = null; scheduleTick(false);
        return { items: [{ label: 'Ready', value: 'Sit comfortably, then tick Start' }].concat(plan), table, note };
      }
      const now = clock.now();
      if (startedAt === null) startedAt = now;
      const sec = (now - startedAt) / 1000;
      if (sec >= tl.total) {
        if (last !== 'done' && v.sound) tone(528, 600);
        last = 'done'; scheduleTick(false);
        return { items: [{ label: 'Done', value: `${cycles} breath${cycles === 1 ? '' : 's'} in ${mmss(tl.total)}. Breathe normally.`, highlight: true }].concat(plan.slice(0, 1), [{ label: 'Again?', value: 'Untick and tick Start' }]), table, note };
      }
      let i = 0;
      while (i < tl.steps.length - 1 && tl.steps[i + 1].start <= sec) i++;
      const cur = tl.steps[i], next = tl.steps[i + 1];
      const left = cur.start + cur.dur - sec;
      if (last !== i && v.sound) tone(cur.name === 'Breathe in' ? 440 : cur.name === 'Breathe out' ? 330 : 392, 250);
      last = i;
      scheduleTick(true);
      return {
        items: [
          { label: `${cur.name.toUpperCase()} · breath ${cur.cycle} of ${cycles}`, value: mmss(left), highlight: true },
          { label: 'Next', value: next ? `${next.name} ${next.dur} s` : 'Finish' },
          { label: 'Time left', value: mmss(tl.total - sec) }
        ],
        bars: [{ label: cur.name, value: cur.dur - left, max: cur.dur, display: `${Math.ceil(left - 1e-9)} s` },
          { label: 'Whole session', value: sec, max: tl.total, display: `${Math.floor(sec / tl.total * 100)}%` }],
        table, note
      };
    }
  };
  return { meta, spec, parseCounts, timeline, clock };
});
