(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'bmr-and-calorie-calculator', name: 'BMR & Calorie Calculator', tagline: 'Daily calories to maintain, lose or gain weight',
    features: ['Mifflin-St Jeor BMR (the formula dietitians use most)', 'Katch-McArdle too if you know your body fat', 'Height in cm or feet and inches (5\'7")', 'Calories to maintain, and to lose or gain 0.25, 0.5 or 1 kg a week', 'Flags targets below a safe minimum'] };

  const ACTIVITY = {
    sedentary: { label: 'Little or no exercise (desk job)', factor: 1.2 },
    light: { label: 'Light: exercise 1-3 days a week', factor: 1.375 },
    moderate: { label: 'Moderate: exercise 3-5 days a week', factor: 1.55 },
    active: { label: 'Active: hard exercise 6-7 days a week', factor: 1.725 },
    athlete: { label: 'Very active: physical job or training twice a day', factor: 1.9 }
  };
  const KCAL_PER_KG = 7700; // energy in 1 kg of body fat, the usual planning figure
  const PLANS = [['Lose 1 kg a week', -1], ['Lose 0.5 kg a week', -0.5], ['Lose 0.25 kg a week', -0.25], ['Maintain weight', 0], ['Gain 0.25 kg a week', 0.25], ['Gain 0.5 kg a week', 0.5]];

  /** Mifflin-St Jeor (1990): 10 kg + 6.25 cm − 5 age + 5 (men) or − 161 (women). */
  function mifflin(sex, kg, cm, age) { return 10 * kg + 6.25 * cm - 5 * age + (sex === 'male' ? 5 : -161); }
  /** Katch-McArdle: 370 + 21.6 × lean body mass (kg). */
  function katch(kg, bodyFat) { return 370 + 21.6 * kg * (1 - bodyFat / 100); }

  /** "170", "5'7", "5' 7\"", "5 ft 7 in" or "5 ft" -> centimetres. */
  function heightCm(value) {
    const s = String(value === undefined || value === null ? '' : value).trim().toLowerCase();
    const m = /^(\d+(?:\.\d+)?)\s*(?:'|’|ft|feet|foot)\s*(?:(\d+(?:\.\d+)?)\s*(?:"|”|in|inch|inches)?)?$/.exec(s);
    if (m) {
      const ft = L.num(m[1], 'Feet', { min: 3, max: 8 }), inch = m[2] === undefined ? 0 : L.num(m[2], 'Inches', { min: 0, max: 11.99 });
      return (ft * 12 + inch) * 2.54;
    }
    return L.num(s, 'Height', { min: 100, max: 250 });
  }

  const spec = {
    inputs: [
      { id: 'sex', label: 'Sex', type: 'select', value: 'male', options: [{ value: 'male', label: 'Male' }, { value: 'female', label: 'Female' }] },
      { id: 'age', label: 'Age (years)', type: 'number', value: '30' },
      { id: 'weight', label: 'Weight (kg)', type: 'number', value: '70' },
      { id: 'height', label: 'Height (cm, or feet and inches like 5\'9")', type: 'text', value: '175' },
      { id: 'activity', label: 'Activity level', type: 'select', value: 'moderate', options: Object.keys(ACTIVITY).map(k => ({ value: k, label: ACTIVITY[k].label })) },
      { id: 'bodyfat', label: 'Body fat % (optional, for Katch-McArdle)', type: 'number', value: '' }
    ],
    compute(v) {
      const sex = v.sex || 'male';
      L.choice({ male: 1, female: 1 }, sex, 'sex');
      const age = L.num(v.age, 'Age', { min: 18, max: 100 });
      const kg = L.num(v.weight, 'Weight', { min: 30, max: 300 });
      const cm = heightCm(v.height);
      if (cm < 100 || cm > 250) L.fail('Height must be between 100 and 250 cm (3 ft 4 in to 8 ft 2 in).');
      const act = L.choice(ACTIVITY, v.activity || 'moderate', 'activity level');
      const bfText = v.bodyfat === undefined || v.bodyfat === null ? '' : String(v.bodyfat).trim();
      const bf = bfText === '' ? null : L.num(bfText, 'Body fat', { min: 3, max: 60 });
      const bmrM = mifflin(sex, kg, cm, age), bmr = bf === null ? bmrM : katch(kg, bf);
      const tdee = bmr * act.factor, floor = sex === 'male' ? 1500 : 1200;
      const k = x => L.fmt(Math.round(x), 0) + ' kcal';
      const rows = PLANS.map(([label, perWeek]) => {
        const kcal = tdee + perWeek * KCAL_PER_KG / 7;
        const warn = kcal < floor ? 'Below the usual safe minimum of ' + L.fmt(floor, 0) : kcal < bmr ? 'Below your BMR' : '';
        return [label, k(kcal), (perWeek > 0 ? '+' : perWeek < 0 ? '−' : '') + L.fmt(Math.abs(Math.round(perWeek * KCAL_PER_KG / 7)), 0), warn || 'OK'];
      });
      const items = [
        { label: 'Calories to maintain your weight', value: k(tdee) + ' a day' },
        { label: 'BMR (calories at complete rest)', value: k(bmr) + (bf === null ? ' (Mifflin-St Jeor)' : ' (Katch-McArdle)') },
        { label: 'To lose 0.5 kg a week', value: rows[1][1] },
        { label: 'To gain 0.25 kg a week', value: rows[4][1] }
      ];
      if (bf !== null) items.push({ label: 'BMR by Mifflin-St Jeor, for comparison', value: k(bmrM) });
      items.push({ label: 'Height used', value: L.fmt(cm, 1) + ' cm' });
      return {
        items,
        table: { caption: 'Daily calories for each goal', columns: ['Goal', 'Calories a day', 'Change', 'Check'], rows },
        note: 'Estimates for healthy adults, usually within about 10% of a measured value. 1 kg of body fat is taken as 7,700 kcal, so 0.5 kg a week is about 550 kcal a day. Weigh yourself for 2 to 3 weeks and adjust. Not for pregnancy, breastfeeding or medical diets; ask a doctor or dietitian.'
      };
    }
  };
  return { meta, spec, mifflin, katch, heightCm };
});
