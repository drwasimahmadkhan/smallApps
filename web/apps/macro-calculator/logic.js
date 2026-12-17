(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'macro-calculator', name: 'Macro Calculator', tagline: 'Protein, carbs and fat targets',
    features: ['Daily calories from the Mifflin-St Jeor formula and your activity level, or your own calorie target', 'Goal: lose, keep or gain weight',
      'Protein set in grams per kg of body weight, fat as a share of calories, carbs fill the rest', 'Grams and calories per day and per meal'] };

  const ACTIVITY = { sedentary: 1.2, light: 1.375, moderate: 1.55, active: 1.725, very: 1.9 };
  const GOAL = { lose: -500, mild_lose: -250, keep: 0, mild_gain: 250, gain: 500 };

  /** Mifflin-St Jeor resting energy (kcal/day). */
  function bmr(sex, kg, cm, age) { return 10 * kg + 6.25 * cm - 5 * age + (sex === 'male' ? 5 : -161); }

  /** Split calories: protein g/kg, fat % of calories, carbs the remainder (4 / 4 / 9 kcal per gram). */
  function macros(kcal, kg, proteinPerKg, fatPct) {
    const proteinG = kg * proteinPerKg, proteinK = proteinG * 4;
    const fatK = kcal * fatPct / 100, fatG = fatK / 9;
    const carbK = kcal - proteinK - fatK;
    return { proteinG, proteinK, fatG, fatK, carbG: carbK / 4, carbK };
  }

  const spec = {
    inputs: [
      { id: 'sex', label: 'Sex', type: 'select', value: 'male', options: [{ value: 'male', label: 'Male' }, { value: 'female', label: 'Female' }] },
      { id: 'age', label: 'Age (years)', type: 'number', value: '30' },
      { id: 'weight', label: 'Weight (kg)', type: 'number', value: '70' },
      { id: 'height', label: 'Height (cm)', type: 'number', value: '175' },
      { id: 'activity', label: 'Activity level', type: 'select', value: 'moderate', options: [
        { value: 'sedentary', label: 'Little or no exercise (×1.2)' }, { value: 'light', label: 'Light exercise 1-3 days a week (×1.375)' },
        { value: 'moderate', label: 'Moderate exercise 3-5 days a week (×1.55)' }, { value: 'active', label: 'Hard exercise 6-7 days a week (×1.725)' },
        { value: 'very', label: 'Very hard exercise or a physical job (×1.9)' }] },
      { id: 'goal', label: 'Goal', type: 'select', value: 'keep', options: [
        { value: 'lose', label: 'Lose about 0.5 kg a week (−500 kcal)' }, { value: 'mild_lose', label: 'Lose slowly (−250 kcal)' }, { value: 'keep', label: 'Keep my weight' },
        { value: 'mild_gain', label: 'Gain slowly (+250 kcal)' }, { value: 'gain', label: 'Gain faster (+500 kcal)' }] },
      { id: 'calories', label: 'Own calorie target (kcal, optional)', type: 'number', value: '', help: 'Leave blank to use the calculated target.' },
      { id: 'protein', label: 'Protein (g per kg of body weight)', type: 'number', value: '1.6', help: '0.8 is the minimum for adults; 1.6 to 2.2 suits strength training or dieting.' },
      { id: 'fat', label: 'Fat (% of calories)', type: 'number', value: '25', help: 'Guidelines suggest 20 to 35%.' },
      { id: 'meals', label: 'Meals per day', type: 'number', value: '3' }
    ],
    compute(v) {
      const sex = L.choice({ male: 'male', female: 'female' }, v.sex, 'sex');
      const age = L.num(v.age, 'Age', { integer: true, min: 15, max: 100 });
      const kg = L.num(v.weight, 'Weight', { min: 30, max: 300 });
      const cm = L.num(v.height, 'Height', { min: 120, max: 230 });
      const factor = L.choice(ACTIVITY, v.activity, 'activity level');
      const adj = L.choice(GOAL, v.goal, 'goal');
      const perKg = L.num(v.protein, 'Protein per kg', { min: 0.5, max: 3.5 });
      const fatPct = L.num(v.fat, 'Fat percentage', { min: 10, max: 60 });
      const meals = L.num(v.meals, 'Meals per day', { integer: true, min: 1, max: 8 });
      const rest = bmr(sex, kg, cm, age), tdee = rest * factor;
      const own = String(v.calories === undefined || v.calories === null ? '' : v.calories).trim();
      const kcal = own ? L.num(own, 'Own calorie target', { min: 800, max: 6000 }) : Math.round(tdee + adj);
      const m = macros(kcal, kg, perKg, fatPct);
      if (m.carbK < 0) L.fail(`Protein (${Math.round(m.proteinK)} kcal) and fat (${Math.round(m.fatK)} kcal) already go over ${kcal} kcal. Lower the protein or fat setting, or raise the calories.`);
      const pc = k => L.fmt(k / kcal * 100, 0) + '%';
      const g = x => L.fmt(x, 0) + ' g';
      const floor = sex === 'male' ? 1500 : 1200;
      const notes = ['Estimates for healthy adults; needs vary. Ask a doctor or dietitian if you are pregnant, diabetic or have kidney disease.'];
      if (kcal < floor) notes.unshift(`${kcal} kcal is below the ${floor} kcal often given as the lowest safe intake without medical supervision.`);
      return {
        items: [
          { label: 'Daily calories', value: L.fmt(kcal, 0) + ' kcal' + (own ? ' (your target)' : ''), highlight: true },
          { label: 'Protein', value: `${g(m.proteinG)} (${L.fmt(m.proteinK, 0)} kcal, ${pc(m.proteinK)})` },
          { label: 'Carbohydrates', value: `${g(m.carbG)} (${L.fmt(m.carbK, 0)} kcal, ${pc(m.carbK)})` },
          { label: 'Fat', value: `${g(m.fatG)} (${L.fmt(m.fatK, 0)} kcal, ${pc(m.fatK)})` },
          { label: 'Resting energy (BMR)', value: L.fmt(rest, 0) + ' kcal' },
          { label: 'Maintenance (TDEE)', value: L.fmt(tdee, 0) + ' kcal' }
        ],
        table: { caption: `Per meal (${meals} a day)`, columns: ['Nutrient', 'Per day', 'Per meal'], rows: [
          ['Protein', g(m.proteinG), g(m.proteinG / meals)], ['Carbohydrates', g(m.carbG), g(m.carbG / meals)], ['Fat', g(m.fatG), g(m.fatG / meals)],
          ['Calories', L.fmt(kcal, 0) + ' kcal', L.fmt(kcal / meals, 0) + ' kcal']] },
        bars: [{ label: 'Protein', value: m.proteinK, display: pc(m.proteinK) }, { label: 'Carbs', value: m.carbK, display: pc(m.carbK) }, { label: 'Fat', value: m.fatK, display: pc(m.fatK) }],
        note: notes.join(' ')
      };
    }
  };
  return { meta, spec, bmr, macros };
});
