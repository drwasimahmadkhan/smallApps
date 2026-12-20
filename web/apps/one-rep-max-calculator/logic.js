(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'one-rep-max-calculator', name: 'One Rep Max Calculator', tagline: 'Estimate your 1RM and training weights',
    features: ['Epley and Brzycki estimates', 'Works in kg or lb', 'Training weights from 50% to 95%', 'Rounds to your smallest plate step'] };
  function epley(w, r) { return r === 1 ? w : w * (1 + r / 30); }
  function brzycki(w, r) { return w * 36 / (37 - r); }
  function roundTo(x, step) { return Math.round(x / step) * step; }
  const spec = {
    inputs: [
      { id: 'w', label: 'Weight lifted', type: 'number', value: '80' },
      { id: 'r', label: 'Reps done (1 to 12)', type: 'number', value: '5' },
      { id: 'unit', label: 'Unit', type: 'select', value: 'kg', options: [{ value: 'kg', label: 'kg' }, { value: 'lb', label: 'lb' }] },
      { id: 'step', label: 'Round to', type: 'number', value: '2.5' }
    ],
    compute(v) {
      const w = L.num(v.w, 'Weight', { min: 1, max: 1000 }), r = L.num(v.r, 'Reps', { integer: true, min: 1, max: 12 }), step = L.num(v.step, 'Round to', { min: 0.1, max: 25 });
      if (v.unit !== 'kg' && v.unit !== 'lb') L.fail('Choose kg or lb.');
      const e = epley(w, r), b = brzycki(w, r), avg = (e + b) / 2, u = v.unit;
      const other = u === 'kg' ? L.fmt(avg / 0.45359237, 1) + ' lb' : L.fmt(avg * 0.45359237, 1) + ' kg';
      // The lightest row (50%) must still round to at least one step, or the table would show 0.
      if (roundTo(avg * 0.5, step) <= 0) L.fail(`Rounding to ${L.fmtSmart(step)} ${u} is too coarse for these weights. Use a smaller step.`);
      const rows = [95, 90, 85, 80, 75, 70, 60, 50].map(p => [p + '%', L.fmtSmart(roundTo(avg * p / 100, step)) + ' ' + u, String(Math.max(1, Math.round(37 - 36 * p / 100)))]);
      return { items: [{ label: 'Estimated 1 rep max', value: L.fmtSmart(roundTo(avg, step)) + ' ' + u, highlight: true }, { label: 'Epley', value: L.fmt(e, 1) + ' ' + u }, { label: 'Brzycki', value: L.fmt(b, 1) + ' ' + u }, { label: 'In ' + (u === 'kg' ? 'pounds' : 'kilograms') + ' (before rounding)', value: other }],
        table: { caption: 'Training weights', columns: ['Of 1RM', 'Weight', 'About how many reps'], rows },
        note: 'Most accurate from sets of 10 reps or fewer. Test a true maximum only with a spotter.' };
    }
  };
  return { meta, spec, epley, brzycki, roundTo };
});
