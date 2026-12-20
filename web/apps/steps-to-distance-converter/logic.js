(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'steps-to-distance-converter', name: 'Steps to Distance Converter', tagline: 'Steps to kilometres and calories',
    features: ['Step length estimated from your height, or typed in if you measured it', 'Distance in kilometres and miles', 'Walking time at a slow, normal or brisk pace', 'Calories from standard MET values and your weight', 'Steps needed for 1 km, and for common daily step goals'] };

  // Walking paces with MET values from the Compendium of Physical Activities (2011).
  const PACES = {
    slow: { label: 'Slow stroll (about 3.2 km/h)', kmh: 3.2, met: 2.8 },
    normal: { label: 'Normal walk (about 4.8 km/h)', kmh: 4.8, met: 3.5 },
    brisk: { label: 'Brisk walk (about 5.6 km/h)', kmh: 5.6, met: 4.3 }
  };
  const STEP_PER_HEIGHT = 0.414; // average walking step length is about 41.4% of height
  const KM_PER_MILE = 1.609344;

  function hm(hours) {
    const mins = Math.round(hours * 60);
    const h = Math.floor(mins / 60), m = mins % 60;
    return h ? `${L.fmt(h, 0)} h ${m} min` : `${m} min`;
  }

  /** Distance, time and calories for `steps` walking steps. */
  function walk(steps, stepCm, kg, pace) {
    const km = steps * stepCm / 100000;
    const hours = km / pace.kmh;
    return { km, miles: km / KM_PER_MILE, hours, kcal: pace.met * kg * hours, netKcal: (pace.met - 1) * kg * hours };
  }

  function optional(value, label, opts) {
    const s = value === undefined || value === null ? '' : String(value).trim();
    return s === '' ? null : L.num(s, label, opts);
  }

  const spec = {
    inputs: [
      { id: 'steps', label: 'Steps', type: 'number', value: '10000' },
      { id: 'height', label: 'Your height (cm)', type: 'number', value: '170' },
      { id: 'step', label: 'Step length in cm (optional, if you measured it)', type: 'number', value: '', help: 'Walk 10 normal steps, measure the distance and divide by 10. Leave blank to estimate from height.' },
      { id: 'weight', label: 'Your weight (kg)', type: 'number', value: '70' },
      { id: 'pace', label: 'Walking pace', type: 'select', value: 'normal', options: Object.keys(PACES).map(k => ({ value: k, label: PACES[k].label })) }
    ],
    compute(v) {
      const steps = L.num(v.steps, 'Steps', { integer: true, min: 0, max: 500000 });
      const pace = L.choice(PACES, v.pace || 'normal', 'walking pace');
      const kg = L.num(v.weight, 'Weight', { min: 20, max: 300 });
      const typed = optional(v.step, 'Step length', { min: 30, max: 150 });
      let stepCm, how;
      if (typed !== null) { stepCm = typed; how = 'as you measured it'; }
      else {
        const height = L.num(v.height, 'Height', { min: 100, max: 250 });
        stepCm = height * STEP_PER_HEIGHT; how = `estimated as 0.414 × ${L.fmtSmart(height, 1)} cm`;
      }
      const w = walk(steps, stepCm, kg, pace);
      const items = [
        { label: 'Distance', value: L.fmt(w.km, 2) + ' km', highlight: true },
        { label: 'In miles', value: L.fmt(w.miles, 2) + ' miles' },
        { label: 'Walking time at this pace', value: hm(w.hours) },
        { label: 'Calories burned', value: L.fmt(Math.round(w.kcal), 0) + ' kcal (' + L.fmt(Math.round(w.netKcal), 0) + ' above what you burn at rest)' },
        { label: 'Step length used', value: L.fmt(stepCm, 1) + ' cm, ' + how },
        { label: 'Steps in 1 km', value: L.fmt(Math.round(100000 / stepCm), 0) }
      ];
      const goals = [2000, 5000, 7500, 10000, 15000];
      return {
        items,
        table: { caption: 'Common step goals at your step length and pace', columns: ['Steps', 'Distance', 'Time', 'Calories'],
          rows: goals.map(n => { const g = walk(n, stepCm, kg, pace); return [L.fmt(n, 0), L.fmt(g.km, 2) + ' km', hm(g.hours), L.fmt(Math.round(g.kcal), 0) + ' kcal']; }) },
        note: 'For walking. Calories = MET × weight (kg) × hours, using the Compendium of Physical Activities (2.8, 3.5 and 4.3 METs for the three paces); the total includes what your body burns at rest anyway. Phone and watch step counts and real calories can differ by 10 to 20%. Hills, loads and running burn more.'
      };
    }
  };
  return { meta, spec, walk, PACES };
});
