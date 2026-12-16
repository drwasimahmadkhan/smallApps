(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'heart-rate-zone-calculator', name: 'Heart Rate Zone Calculator', tagline: 'Training zones from your age and resting pulse',
    features: ['Five training zones in beats per minute', 'Karvonen method when you know your resting pulse', 'Tanaka max heart rate formula', 'Use your own tested maximum if you have one'] };
  const ZONES = [['Zone 1 – very light (recovery)', 50, 60], ['Zone 2 – light (fat burn, endurance)', 60, 70], ['Zone 3 – moderate (aerobic)', 70, 80], ['Zone 4 – hard (threshold)', 80, 90], ['Zone 5 – maximum (short bursts)', 90, 100]];
  function maxHR(age) { return Math.round(208 - 0.7 * age); }
  function zones(max, rest) {
    return ZONES.map(([name, a, b]) => { const f = p => Math.round(rest ? rest + (max - rest) * p / 100 : max * p / 100); return [name, f(a), f(b)]; });
  }
  const spec = {
    inputs: [
      { id: 'age', label: 'Age', type: 'number', value: '35' },
      { id: 'rest', label: 'Resting pulse (optional, beats per minute)', type: 'number', value: '' },
      { id: 'max', label: 'Tested maximum heart rate (optional)', type: 'number', value: '' }
    ],
    compute(v) {
      const age = L.num(v.age, 'Age', { min: 10, max: 100 });
      const opt = (x, label, o) => (x === undefined || x === null || String(x).trim() === '') ? null : L.num(x, label, o);
      const rest = opt(v.rest, 'Resting pulse'), own = opt(v.max, 'Maximum heart rate');
      if (rest !== null && (rest < 30 || rest > 120)) L.fail('Resting pulse should be between 30 and 120.');
      if (own !== null && (own < 100 || own > 230)) L.fail('Maximum heart rate should be between 100 and 230.');
      const max = own !== null ? Math.round(own) : maxHR(age);
      if (rest !== null && rest >= max) L.fail('Resting pulse must be lower than the maximum.');
      return { items: [{ label: 'Maximum heart rate', value: max + ' bpm', highlight: true }, { label: 'Method', value: rest !== null ? 'Karvonen (uses resting pulse)' : 'Percent of maximum' },
        { label: 'Max from', value: own !== null ? 'your tested maximum' : 'Tanaka formula 208 − 0.7 × age' }, { label: 'Easy endurance (zone 2)', value: zones(max, rest)[1][1] + '–' + zones(max, rest)[1][2] + ' bpm' }],
        table: { caption: 'Your zones', columns: ['Zone', 'From (bpm)', 'To (bpm)'], rows: zones(max, rest) },
        note: 'Formulas are averages and can be off by 10 or more beats. If you have a heart condition or take medicine that changes your pulse, ask your doctor first.' };
    }
  };
  return { meta, spec, maxHR, zones };
});
