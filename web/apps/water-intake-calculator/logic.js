(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'water-intake-calculator', name: 'Water Intake Calculator', tagline: 'Daily water target from weight and activity',
    features: ['Daily target from body weight', 'Adds for exercise and hot weather', 'In litres and glasses', 'Spread across your waking hours, with a warning above 1 litre an hour'] };
  // L.num also reads 0x46 or 0b101 as numbers; a weight typed that way is a typo, so only plain decimals are accepted.
  function plainNum(x, label, o) {
    if (!/^[-+]?(\d+\.?\d*|\.\d+)$/.test(String(x === undefined ? '' : x).trim().replace(/,/g, ''))) L.fail(`Enter a valid number for ${label}.`);
    return L.num(x, label, o);
  }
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
      const kg = plainNum(v.kg, 'Weight', { min: 20, max: 300 });
      const ex = String(v.ex === undefined ? '' : v.ex).trim() === '' ? 0 : plainNum(v.ex, 'Exercise minutes', { min: 0 });
      if (ex > 600) L.fail('Exercise must be 0 to 600 minutes.');
      const litres = target(kg, ex, v.hot), glass = plainNum(v.glass, 'Glass size', { min: 50, max: 2000 }), hours = plainNum(v.hours, 'Waking hours', { min: 4, max: 24 });
      const glasses = Math.ceil(litres * 1000 / glass), perHour = litres / hours;
      const items = [{ label: 'Daily water', value: L.fmt(litres, 1) + ' litres', highlight: true }, { label: 'Glasses', value: `${glasses} × ${L.fmtSmart(glass)} ml` }, { label: 'One glass about every', value: L.fmt(hours * 60 / glasses, 0) + ' minutes' },
        { label: 'Base for your weight', value: L.fmt(kg * 0.033, 2) + ' litres (33 ml per kg)' }, { label: 'Extra for exercise and heat', value: L.fmt(litres - kg * 0.033, 2) + ' litres' },
        { label: 'Per waking hour', value: L.fmt(perHour * 1000, 0) + ' ml' }];
      // Healthy kidneys clear roughly 0.8 to 1 litre an hour; drinking faster than that for hours risks low blood sodium.
      if (perHour > 1) items.unshift({ label: 'Warning', value: `That is over 1 litre an hour (${L.fmt(perHour, 2)} l). Do not force this much: spread it over more hours, drink to thirst during long exercise and use drinks with salts.`, highlight: true });
      return { items, highlightFirst: perHour <= 1,
        note: 'A general guide for healthy adults that includes all drinks; food also provides about a fifth of daily water. Children, pregnant or breastfeeding people, and anyone with kidney or heart conditions should follow their doctor\'s advice.' };
    }
  };
  return { meta, spec, target };
});
