(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'sleep-calculator', name: 'Sleep Calculator', tagline: 'Best bedtime or wake time by sleep cycles',
    features: ['When to go to bed for a set wake-up time, or when to wake for a set bedtime', 'Counts whole sleep cycles (about 90 minutes each) so you wake between cycles',
      'Adds the time it takes you to fall asleep', 'Marks the options that give adults the recommended 7 to 9 hours'] };

  function parseTime(s) {
    const t = String(s || '').trim().toLowerCase().replace(/\./g, '');
    let m = /^(\d{1,2})(?::(\d{2}))?\s*(am|pm)$/.exec(t);
    if (m) {
      const h = Number(m[1]), mi = Number(m[2] || 0);
      if (h < 1 || h > 12 || mi > 59) L.fail(`"${s}" is not a real time.`);
      return (h % 12 + (m[3] === 'pm' ? 12 : 0)) * 60 + mi;
    }
    m = /^(\d{1,2}):(\d{2})$/.exec(t);
    if (!m) L.fail('Enter the time like 06:30 or 6:30 am.');
    return L.num(m[1], 'Hour', { integer: true, min: 0, max: 23 }) * 60 + L.num(m[2], 'Minutes', { integer: true, min: 0, max: 59 });
  }
  const wrap = m => ((m % 1440) + 1440) % 1440;
  function clock(m) {
    const x = wrap(m), h = Math.floor(x / 60), mi = String(x % 60).padStart(2, '0');
    return `${String(h).padStart(2, '0')}:${mi} (${h % 12 || 12}:${mi} ${h < 12 ? 'am' : 'pm'})`;
  }
  const dur = m => `${Math.floor(m / 60)} h${m % 60 ? ' ' + (m % 60) + ' min' : ''}`;

  /** Options for 6 down to 3 cycles. mode 'wake': time is the wake-up time; mode 'bed': time is when you get into bed. */
  function options(mode, time, latency, cycle) {
    return [6, 5, 4, 3].map(c => {
      const sleep = c * cycle;
      const bed = mode === 'wake' ? time - sleep - latency : time;
      const wake = mode === 'wake' ? time : time + latency + sleep;
      return { cycles: c, sleep, bed, asleep: bed + latency, wake, good: sleep >= 420 && sleep <= 540 };
    });
  }

  const spec = {
    inputs: [
      { id: 'mode', label: 'I want to', type: 'select', value: 'wake', options: [{ value: 'wake', label: 'Wake up at this time: when should I go to bed?' }, { value: 'bed', label: 'Go to bed at this time: when should I wake up?' }] },
      { id: 'time', label: 'Time', type: 'time', value: '06:30' },
      { id: 'latency', label: 'Minutes it takes you to fall asleep', type: 'number', value: '15' },
      { id: 'cycle', label: 'Length of one sleep cycle (minutes)', type: 'number', value: '90', help: 'About 90 on average; it varies from roughly 70 to 120 minutes between people and through the night.' }
    ],
    compute(v) {
      const mode = v.mode || 'wake';
      if (!Object.hasOwn({ wake: 1, bed: 1 }, mode)) L.fail('Choose whether you are setting a wake-up time or a bedtime.');
      const time = parseTime(v.time);
      const latency = L.num(v.latency, 'Minutes to fall asleep', { integer: true, min: 0, max: 120 });
      const cycle = L.num(v.cycle, 'Cycle length', { integer: true, min: 60, max: 120 });
      const opts = options(mode, time, latency, cycle);
      // The good option nearest 8 hours (the middle of 7 to 9); with long cycles where none fits, the longest sleep.
      const best = opts.filter(o => o.good).sort((a, b) => Math.abs(a.sleep - 480) - Math.abs(b.sleep - 480) || b.sleep - a.sleep)[0] || opts[0];
      const wake = mode === 'wake';
      return {
        items: [
          { label: wake ? 'Go to bed at' : 'Wake up at', value: clock(wake ? best.bed : best.wake) + ` for ${best.cycles} cycles (${dur(best.sleep)} of sleep)` },
          { label: 'Other good times', value: opts.filter(o => o.good && o !== best).map(o => clock(wake ? o.bed : o.wake) + ` (${o.cycles} cycles)`).join(', ') || 'none' },
          { label: wake ? 'Then you wake at' : 'You fall asleep around', value: clock(wake ? time : best.asleep) },
          { label: 'Short-night options', value: opts.filter(o => !o.good && o.sleep < 420).map(o => clock(wake ? o.bed : o.wake) + ` (${dur(o.sleep)})`).join(', ') || 'none' }
        ],
        table: { columns: ['Cycles', 'Sleep', wake ? 'Go to bed' : 'Get into bed', 'Fall asleep', 'Wake up', 'Meets 7 to 9 h'],
          rows: opts.map(o => [o.cycles, dur(o.sleep), clock(o.bed), clock(o.asleep), clock(o.wake), o.good ? 'Yes' : 'No']) },
        note: 'Adults are advised to sleep 7 to 9 hours a night. Cycle timing is an average, not a medical measurement; if you often feel unrested, talk to a doctor.'
      };
    }
  };
  return { meta, spec, options, parseTime, clock };
});
