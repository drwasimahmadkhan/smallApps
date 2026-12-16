(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'water-intake-calculator', name: 'Water Intake Calculator', tagline: 'Daily water target from weight and activity',
    features: ['Daily target from body weight', 'Adds for exercise and hot weather', 'In litres and glasses', 'Spread across your waking hours'] };
  function target(kg, exerciseMin, hot) { return kg * 0.033 + exerciseMin / 30 * 0.35 + (hot ? 0.5 : 0); }
  const spec = {
    inputs: [
      { id: 'kg', label: 'Weight (kg)', type: 'number', value: '70' },
      { id: 'ex', label: 'Exercise today (minutes)', type: 'number', value: '30' },
      { id: 'hot', label: 'Hot weather or sweating a lot', type: 'checkbox', value: false },
      { id: 'glass', label: 'Glass size (ml)', type: 'number', value: '250' },
      { id: 'hours', label: 'Waking hours', type: 'number', value: '16' }
    ],
    compute(v) {
      const kg = L.num(v.kg, 'Weight', { min: 20, max: 300 });
      const ex = String(v.ex === undefined ? '' : v.ex).trim() === '' ? 0 : L.num(v.ex, 'Exercise minutes', { min: 0 });
      if (ex > 600) L.fail('Exercise must be 0 to 600 minutes.');
      const litres = target(kg, ex, v.hot), glass = L.num(v.glass, 'Glass size', { min: 50, max: 2000 }), hours = L.num(v.hours, 'Waking hours', { min: 4, max: 24 });
      const glasses = Math.ceil(litres * 1000 / glass);
      return { items: [{ label: 'Daily water', value: L.fmt(litres, 1) + ' litres', highlight: true }, { label: 'Glasses', value: `${glasses} × ${L.fmtSmart(glass)} ml` }, { label: 'One glass about every', value: L.fmt(hours * 60 / glasses, 0) + ' minutes' },
        { label: 'Base for your weight', value: L.fmt(kg * 0.033, 2) + ' litres (33 ml per kg)' }, { label: 'Extra for exercise and heat', value: L.fmt(litres - kg * 0.033, 2) + ' litres' }],
        note: 'A general guide that includes drinks; food also provides water. People with kidney or heart conditions should follow their doctor\'s advice.' };
    }
  };
  return { meta, spec, target };
});
