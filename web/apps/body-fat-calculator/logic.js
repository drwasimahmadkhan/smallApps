(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'body-fat-calculator', name: 'Body Fat Calculator', tagline: 'Body fat percentage by the US Navy method',
    features: ['US Navy tape-measure formula for men and women', 'Centimetres or inches', 'Category from the American Council on Exercise chart', 'Fat and lean mass if you add your weight'] };

  // American Council on Exercise ranges: [upper limit (exclusive), name].
  const ACE = {
    male: [[6, 'Essential fat'], [14, 'Athletes'], [18, 'Fitness'], [25, 'Average'], [Infinity, 'Obese']],
    female: [[14, 'Essential fat'], [21, 'Athletes'], [25, 'Fitness'], [32, 'Average'], [Infinity, 'Obese']]
  };
  const UNITS = { cm: 1, in: 2.54 };

  /**
   * US Navy formula (Hodgdon and Beckett), measurements in cm:
   * men   495 / (1.0324 − 0.19077 log10(waist − neck) + 0.15456 log10(height)) − 450
   * women 495 / (1.29579 − 0.35004 log10(waist + hip − neck) + 0.22100 log10(height)) − 450
   */
  function navy(sex, height, neck, waist, hip) {
    if (sex === 'male') {
      if (waist <= neck) L.fail('The waist must be bigger than the neck for this formula.');
      return 495 / (1.0324 - 0.19077 * Math.log10(waist - neck) + 0.15456 * Math.log10(height)) - 450;
    }
    if (waist + hip <= neck) L.fail('Waist plus hip must be bigger than the neck for this formula.');
    return 495 / (1.29579 - 0.35004 * Math.log10(waist + hip - neck) + 0.22100 * Math.log10(height)) - 450;
  }
  function category(sex, bf) { return ACE[sex].find(c => bf < c[0])[1]; }

  const spec = {
    inputs: [
      { id: 'sex', label: 'Sex', type: 'select', value: 'male', options: [{ value: 'male', label: 'Male' }, { value: 'female', label: 'Female' }] },
      { id: 'unit', label: 'Measurements in', type: 'select', value: 'cm', options: [{ value: 'cm', label: 'Centimetres' }, { value: 'in', label: 'Inches' }] },
      { id: 'height', label: 'Height', type: 'number', value: '178' },
      { id: 'neck', label: 'Neck (just below the Adam\'s apple)', type: 'number', value: '38' },
      { id: 'waist', label: 'Waist (men: at the navel; women: narrowest point)', type: 'number', value: '86' },
      { id: 'hip', label: 'Hip, widest point (women only)', type: 'number', value: '' },
      { id: 'weight', label: 'Weight in kg (optional, for fat and lean mass)', type: 'number', value: '' }
    ],
    compute(v) {
      const sex = v.sex || 'male';
      L.choice(ACE, sex, 'sex');
      const f = L.choice(UNITS, v.unit || 'cm', 'unit');
      const u = v.unit === 'in' ? 'in' : 'cm';
      const lim = (lo, hi) => ({ min: L.round(lo / f, 1), max: L.round(hi / f, 1) });
      const height = L.num(v.height, 'Height', lim(120, 230)) * f;
      const neck = L.num(v.neck, 'Neck', lim(20, 70)) * f;
      const waist = L.num(v.waist, 'Waist', lim(40, 200)) * f;
      let hip = 0;
      if (sex === 'female') hip = L.num(v.hip, 'Hip', lim(50, 200)) * f;
      const wText = v.weight === undefined || v.weight === null ? '' : String(v.weight).trim();
      const kg = wText === '' ? null : L.num(wText, 'Weight', { min: 30, max: 300 });
      const bf = navy(sex, height, neck, waist, hip);
      if (!(bf >= 2 && bf <= 70)) L.fail(`These measurements give ${Number.isFinite(bf) ? L.fmt(bf, 1) + '%' : 'no sensible result'}, which is outside what the formula can measure. Please re-measure, keeping the tape level and snug.`);
      const items = [
        { label: 'Body fat', value: L.fmt(bf, 1) + '%' },
        { label: 'Category (ACE chart)', value: category(sex, bf) },
        { label: 'Healthy "fitness" range for ' + (sex === 'male' ? 'men' : 'women'), value: sex === 'male' ? '14% to 17%' : '21% to 24%' }
      ];
      if (kg !== null) items.push({ label: 'Fat mass', value: L.fmt(kg * bf / 100, 1) + ' kg' }, { label: 'Lean mass (everything else)', value: L.fmt(kg * (1 - bf / 100), 1) + ' kg' });
      const notes = ['The Navy tape method is usually within about 3 to 4 percentage points of a lab scan. Measure in the morning, take each measurement twice and use the average.'];
      if (u === 'in') notes.push('Inches are converted to centimetres and the metric formula is used; the separate inch version of the formula can differ by about 0.1 point.');
      if (sex === 'male' && String(v.hip || '').trim() !== '') notes.push('The hip measurement is only used for women, so it was ignored.');
      return { items, note: notes.join(' ') };
    }
  };
  return { meta, spec, navy, category };
});
