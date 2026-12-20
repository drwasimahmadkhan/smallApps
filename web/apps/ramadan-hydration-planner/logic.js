(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'ramadan-hydration-planner', name: 'Ramadan Hydration Planner', tagline: 'Water plan between iftar and sehri',
    features: ['Spreads your daily water target over the hours you can drink: iftar, the evening and sehri', 'One glass at iftar, about a quarter at sehri, the rest evenly through the evening',
      'Stops 30 minutes before bed and 10 minutes before sehri ends', 'Warns when the plan would crowd glasses less than 20 minutes apart'] };

  function parseTime(s, label) {
    const t = String(s || '').trim().toLowerCase().replace(/\./g, '');
    let m = /^(\d{1,2})(?::(\d{2}))?\s*(am|pm)$/.exec(t);
    if (m) {
      const h = +m[1], mi = +(m[2] || 0);
      if (h < 1 || h > 12 || mi > 59) L.fail(`${label}: "${s}" is not a real time.`);
      return (h % 12 + (m[3] === 'pm' ? 12 : 0)) * 60 + mi;
    }
    m = /^(\d{1,2}):(\d{2})$/.exec(t);
    if (!m || +m[1] > 23 || +m[2] > 59) L.fail(`Enter the ${label.toLowerCase()} like 18:05 or 6:05 pm.`);
    return +m[1] * 60 + +m[2];
  }
  const clock = m => { const x = ((Math.round(m) % 1440) + 1440) % 1440; return String(Math.floor(x / 60)).padStart(2, '0') + ':' + String(x % 60).padStart(2, '0'); };
  const r5 = m => Math.round(m / 5) * 5;
  /** n times from a to b inclusive (a alone when n is 1), rounded to 5 minutes. */
  const spread = (a, b, n) => Array.from({ length: n }, (_, i) => r5(n === 1 ? a : a + i * (b - a) / (n - 1)));

  /**
   * Plan in minutes after iftar. Times are given as minutes after midnight; the evening runs from
   * iftar to bedtime, then sleep, then waking for sehri until sehri ends.
   */
  function plan(iftar, bed, wake, end, glasses) {
    const rel = t => ((t - iftar) % 1440 + 1440) % 1440;
    const b = rel(bed), w = rel(wake), e = rel(end);
    if (!(b < w && w < e)) L.fail('Put the times in order: iftar, then bedtime, then waking for sehri, then the end of sehri.');
    if (b < 60) L.fail('Bedtime should be at least an hour after iftar.');
    if (e - w < 15) L.fail('Allow at least 15 minutes between waking for sehri and the end of sehri.');
    const sehriLast = e - 10;
    const cap = Math.floor((sehriLast - w) / 15) + 1;
    const atSehri = glasses < 2 ? 0 : Math.min(Math.max(1, Math.floor(glasses / 4)), cap);
    const evening = glasses - 1 - atSehri;
    const from = 30, to = b - 30;
    if (evening > 1 && (to - from) / (evening - 1) < 20) {
      L.fail(`${evening} glasses between ${clock(iftar + from)} and ${clock(iftar + to)} would be less than 20 minutes apart. Lower the target, or allow more time before bed.`);
    }
    const times = [{ at: 0, when: 'Iftar' }]
      .concat(evening > 0 ? spread(from, to, evening).map(t => ({ at: t, when: 'Evening' })) : [])
      .concat(atSehri > 0 ? spread(w, sehriLast, atSehri).map(t => ({ at: t, when: 'Sehri' })) : []);
    return { times, atSehri, evening, gap: evening > 1 ? (to - from) / (evening - 1) : 0, fastMin: 1440 - e };
  }

  const spec = {
    inputs: [
      { id: 'iftar', label: 'Iftar (maghrib) time', type: 'time', value: '18:00' },
      { id: 'bed', label: 'Bedtime', type: 'time', value: '23:00' },
      { id: 'wake', label: 'Wake up for sehri', type: 'time', value: '03:30' },
      { id: 'end', label: 'Sehri ends (fajr)', type: 'time', value: '04:30', help: 'Use your local timetable; times change through the month.' },
      { id: 'target', label: 'Water target (litres a day)', type: 'number', value: '2.5', help: 'Example only: 2 to 3 litres suits most adults. Ask your doctor if you have kidney or heart problems.' },
      { id: 'glass', label: 'Glass size (ml)', type: 'number', value: '250' }
    ],
    compute(v) {
      const iftar = parseTime(v.iftar, 'Iftar time'), bed = parseTime(v.bed, 'Bedtime'), wake = parseTime(v.wake, 'Sehri wake-up time'), end = parseTime(v.end, 'Sehri end time');
      const litres = L.num(v.target, 'Water target', { min: 0.5, max: 6 });
      const glass = L.num(v.glass, 'Glass size', { min: 100, max: 1000 });
      const glasses = Math.ceil(litres * 1000 / glass - 1e-9);
      if (glasses > 30) L.fail('That is more than 30 glasses. Use a bigger glass size.');
      const p = plan(iftar, bed, wake, end, glasses);
      let sum = 0;
      const rows = p.times.map((t, i) => { sum += glass; return [clock(iftar + t.at), t.when, `Glass ${i + 1}`, L.fmt(glass, 0) + ' ml', L.fmt(sum / 1000, 2) + ' L']; });
      return {
        items: [
          { label: 'Glasses', value: `${glasses} × ${L.fmt(glass, 0)} ml = ${L.fmt(glasses * glass / 1000, 2)} L`, highlight: true },
          { label: 'Split', value: `1 at iftar, ${p.evening} in the evening, ${p.atSehri} at sehri` },
          { label: 'Evening spacing', value: p.evening > 1 ? `about every ${Math.round(p.gap)} minutes` : p.evening === 1 ? 'one glass 30 minutes after iftar' : 'none' },
          { label: 'Fasting hours', value: `${Math.floor(p.fastMin / 60)} h ${String(p.fastMin % 60).padStart(2, '0')} min (sehri end to iftar)` }
        ],
        table: { caption: 'Your water times', columns: ['Time', 'Part', 'Glass', 'Amount', 'Total so far'], rows },
        note: 'Sip rather than gulp, start iftar with water and dates, and go easy on tea, coffee, cola and salty or fried food, which make you thirstier. Watery foods (soup, yoghurt, cucumber, watermelon) add to your intake. Break the fast and get help if you feel faint, confused or stop passing urine.'
      };
    }
  };
  return { meta, spec, plan, parseTime };
});
