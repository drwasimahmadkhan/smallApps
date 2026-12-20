(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'protein-intake-calculator', name: 'Protein Intake Calculator', tagline: 'Daily protein need for your goal',
    features: ['Grams of protein a day from your weight and goal', 'Range and a middle target, split across your meals', 'Uses a goal weight if you are well above a healthy weight', 'Share of your daily calories, checked against the 10-35% guideline', 'How much of everyday foods (eggs, daal, chicken, milk) gives one meal\'s protein'] };

  // Grams of protein per kg of body weight a day: [low, high].
  const GOALS = {
    sedentary: { label: 'Adult, not very active', range: [0.8, 1.0], source: 'the RDA is 0.8 g/kg' },
    active: { label: 'Regular exercise or endurance training', range: [1.2, 1.6], source: 'sports nutrition guidance for active people' },
    muscle: { label: 'Building muscle with strength training', range: [1.6, 2.2], source: 'studies show gains level off around 1.6 g/kg, up to 2.2 g/kg' },
    fatloss: { label: 'Losing fat while strength training', range: [1.6, 2.4], source: 'more protein helps keep muscle while eating less' },
    older: { label: 'Age 65 or older', range: [1.0, 1.2], source: 'expert advice for older adults to protect muscle' },
    pregnant: { label: 'Pregnant (second half of pregnancy)', range: [1.1, 1.1], source: 'the RDA in pregnancy is 1.1 g/kg' },
    breastfeeding: { label: 'Breastfeeding', range: [1.3, 1.3], source: 'the RDA when breastfeeding is 1.3 g/kg' }
  };
  // Approximate protein per everyday serving (USDA food data, rounded).
  const FOODS = [
    ['Egg, 1 large', 6], ['Chicken breast, cooked, 100 g', 31], ['Beef or mutton, lean, cooked, 100 g', 26], ['Fish, cooked, 100 g', 22],
    ['Daal (lentils), cooked, 1 cup', 18], ['Chana (chickpeas), cooked, 1 cup', 14.5], ['Milk, 1 glass (250 ml)', 8], ['Dahi (yogurt), 1 cup', 8.5],
    ['Roti / chapati, 1 medium', 3], ['Peanuts, a handful (30 g)', 7]
  ];

  function optional(value, label, opts) {
    const s = value === undefined || value === null ? '' : String(value).trim();
    return s === '' ? null : L.num(s, label, opts);
  }

  /** Daily protein in grams for a weight (kg) and goal: { low, high, target } (target = middle of the range). */
  function protein(kg, goal) {
    const [lo, hi] = L.choice(GOALS, goal, 'goal').range;
    return { low: kg * lo, high: kg * hi, target: kg * (lo + hi) / 2 };
  }

  const spec = {
    inputs: [
      { id: 'weight', label: 'Your weight (kg)', type: 'number', value: '70' },
      { id: 'goal', label: 'Your goal', type: 'select', value: 'muscle', options: Object.keys(GOALS).map(k => ({ value: k, label: GOALS[k].label })) },
      { id: 'goalWeight', label: 'Goal or healthy weight in kg (optional)', type: 'number', value: '', help: 'If you are well above a healthy weight, protein is usually worked out from your goal weight instead.' },
      { id: 'meals', label: 'Meals a day', type: 'number', value: '3' },
      { id: 'calories', label: 'Calories you eat a day (optional)', type: 'number', value: '' }
    ],
    compute(v) {
      const kg = L.num(v.weight, 'Weight', { min: 30, max: 300 });
      const goalKey = v.goal || 'muscle', goal = L.choice(GOALS, goalKey, 'goal');
      const gw = optional(v.goalWeight, 'Goal weight', { min: 30, max: 300 });
      const meals = L.num(v.meals, 'Meals a day', { integer: true, min: 1, max: 8 });
      const kcal = optional(v.calories, 'Calories a day', { min: 800, max: 6000 });
      const base = gw === null ? kg : gw;
      const p = protein(base, goalKey), target = Math.round(p.target), perMeal = p.target / meals;
      const g = x => L.fmt(Math.round(x), 0) + ' g';
      const range = goal.range[0] === goal.range[1] ? g(p.low) + ' (' + L.fmtSmart(goal.range[0], 2) + ' g per kg)'
        : g(p.low) + ' to ' + g(p.high) + ' (' + L.fmtSmart(goal.range[0], 2) + ' to ' + L.fmtSmart(goal.range[1], 2) + ' g per kg)';
      const items = [
        { label: 'Protein to aim for each day', value: g(p.target), highlight: true },
        { label: 'Healthy range for your goal', value: range },
        { label: 'Per meal (' + meals + ' meal' + (meals === 1 ? '' : 's') + ')', value: L.fmt(perMeal, 0) + ' g' },
        { label: 'Calories from protein', value: L.fmt(target * 4, 0) + ' kcal (4 kcal per gram)' },
        { label: 'Worked out from', value: L.fmtSmart(base, 1) + ' kg' + (gw === null ? ' (your weight)' : ' (your goal weight)') }
      ];
      const notes = ['Based on ' + goal.source + '. Protein from all foods counts, including roti, rice and daal.'];
      if (kcal !== null) {
        const share = target * 4 / kcal * 100;
        items.push({ label: 'Share of your ' + L.fmt(kcal, 0) + ' kcal', value: L.pct(share, 1) + (share > 35 ? ': above the usual 35% upper guideline' : share < 10 ? ': below the usual 10% minimum' : ': within the usual 10 to 35%') });
      }
      if (gw === null && kg >= 100) notes.push('If you are well above a healthy weight, enter a goal weight: working from full body weight can overstate the need.');
      notes.push('People with kidney disease, and anyone told to limit protein, should follow their doctor\'s advice instead. Food values are approximate.');
      return {
        items,
        table: { caption: 'Everyday foods: how much gives one meal\'s protein (' + L.fmt(perMeal, 0) + ' g)', columns: ['Food', 'Protein', 'Servings for one meal'],
          rows: FOODS.map(([name, grams]) => [name, L.fmtSmart(grams, 1) + ' g', L.fmt(perMeal / grams, 1)]) },
        note: notes.join(' ')
      };
    }
  };
  return { meta, spec, protein, GOALS };
});
