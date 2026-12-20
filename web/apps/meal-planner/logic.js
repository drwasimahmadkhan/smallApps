(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'meal-planner', name: 'Meal Planner', tagline: 'Weekly meals with an auto grocery list',
    features: ['Plan breakfast, lunch, dinner and snacks for each day of the week', 'Write each recipe\'s ingredients once, with how many it serves',
      'Grocery list adds up every planned meal, scaled to your household size, merging g and kg, ml and litres, tsp and tbsp',
      'Leaves out what you already have in the pantry and flags dishes with no recipe'] };

  const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];
  const MEALS = ['Breakfast', 'Lunch', 'Dinner', 'Snack'];
  const UNITS = {
    g: ['g', 1], gm: ['g', 1], gram: ['g', 1], grams: ['g', 1], kg: ['g', 1000],
    ml: ['ml', 1], l: ['ml', 1000], litre: ['ml', 1000], litres: ['ml', 1000], liter: ['ml', 1000],
    tsp: ['tsp', 1], tbsp: ['tsp', 3], cup: ['cup', 1], cups: ['cup', 1], pc: ['count', 1], pcs: ['count', 1],
    dozen: ['count', 12], pack: ['pack', 1], packs: ['pack', 1], packet: ['pack', 1], bunch: ['bunch', 1], bunches: ['bunch', 1],
    clove: ['clove', 1], cloves: ['clove', 1]
  };
  const str = x => String(x === undefined || x === null ? '' : x).trim();
  const singular = w => (/oes$/.test(w) ? w.slice(0, -2) : /[^s]s$/.test(w) && w.length > 3 ? w.slice(0, -1) : w);
  const keyOf = name => name.toLowerCase().replace(/\s+/g, ' ').split(' ').map(singular).join(' ');
  const ING = new RegExp('^(\\d+(?:\\.\\d+)?|\\d+\\/\\d+)\\s*(' + Object.keys(UNITS).join('|') + ')?\\s+(.+)$', 'i');

  function amount(text, label) {
    const f = /^(\d+)\/(\d+)$/.exec(text);
    const n = f ? Number(f[1]) / L.num(f[2], label, { positive: true }) : L.num(text, label);
    if (!(n > 0) || n > 1e5) L.fail(`${L.sentence(label)} must be more than 0 and at most 100,000.`);
    return n;
  }

  /** "Name (serves 4): 1 kg chicken, 2 onion, salt" lines -> Map of dish key -> { name, serves, ingredients }. */
  function readRecipes(text) {
    const recipes = new Map();
    L.lines(text).forEach((raw, i) => {
      const line = raw.trim();
      if (!line) return;
      const lab = `Recipe line ${i + 1}`;
      const m = /^(.+?)\s*(?:\(\s*(?:serves\s*)?([^)]*)\))?\s*:\s*(.*)$/i.exec(line);
      if (!m) L.fail(`${lab}: write it as Dish (serves 4): 1 kg chicken, 2 onion, salt.`);
      const name = m[1].trim();
      const serves = m[2] === undefined ? 1 : L.num(m[2], `${lab} servings`, { integer: true, min: 1, max: 100 });
      const ingredients = m[3].split(/[,;]/).map(s => s.trim()).filter(Boolean).map(s => {
        const g = ING.exec(s);
        if (!g) return { name: s, key: keyOf(s), unit: 'none', qty: null };
        const [unit, factor] = g[2] ? UNITS[g[2].toLowerCase()] : ['count', 1];
        const nm = g[3].trim();
        if (L.hasOwn(UNITS, nm.toLowerCase())) L.fail(`${lab}: "${s}" needs an ingredient name after the amount.`);
        return { name: nm, key: keyOf(nm), unit, qty: amount(g[1], `${lab} amount of ${nm}`) * factor, tbsp: /tbsp/i.test(g[2] || '') };
      });
      if (!ingredients.length) L.fail(`${lab}: list the ingredients after the colon, separated by commas.`);
      if (recipes.has(name.toLowerCase())) L.fail(`${lab}: "${name}" already has a recipe above.`);
      recipes.set(name.toLowerCase(), { name, serves, ingredients });
    });
    return recipes;
  }

  function show(it) {
    if (it.qty === null) return 'as needed';
    const q = it.qty;
    if (it.unit === 'g') return q >= 1000 ? L.fmtSmart(q / 1000, 2) + ' kg' : L.fmtSmart(Math.ceil(q), 0) + ' g';
    if (it.unit === 'ml') return q >= 1000 ? L.fmtSmart(q / 1000, 2) + ' l' : L.fmtSmart(Math.ceil(q), 0) + ' ml';
    if (it.unit === 'tsp') return it.tbsp && q >= 3 ? L.fmtSmart(q / 3, 2) + ' tbsp' : L.fmtSmart(q, 2) + ' tsp';
    if (it.unit === 'count') return String(Math.ceil(q - 1e-9));
    return L.fmtSmart(q, 2) + ' ' + it.unit + (q === 1 ? '' : it.unit === 'bunch' ? 'es' : 's');
  }

  const spec = {
    inputs: [
      { id: 'plan', label: 'This week\'s meals', type: 'rows', rowName: 'meal', wide: true, columns: [
        { id: 'day', label: 'Day', type: 'select', value: 'Monday', options: DAYS },
        { id: 'meal', label: 'Meal', type: 'select', value: 'Dinner', options: MEALS },
        { id: 'dish', label: 'Dish', placeholder: 'Daal chawal' }],
        value: [
          { day: 'Monday', meal: 'Lunch', dish: 'Daal chawal' }, { day: 'Monday', meal: 'Dinner', dish: 'Chicken karahi' },
          { day: 'Tuesday', meal: 'Breakfast', dish: 'Paratha omelette' }, { day: 'Tuesday', meal: 'Dinner', dish: 'Aloo anday' },
          { day: 'Wednesday', meal: 'Dinner', dish: 'Daal chawal' }, { day: 'Thursday', meal: 'Dinner', dish: 'Chicken karahi' },
          { day: 'Friday', meal: 'Dinner', dish: 'Nihari' }] },
      { id: 'recipes', label: 'Recipes (one per line: Dish (serves 4): 1 kg chicken, 2 onion, salt)', type: 'textarea', rows: 6, wide: true,
        value: 'Chicken karahi (serves 4): 1 kg chicken, 500 g tomato, 2 tbsp ginger garlic paste, 4 green chilli, 1/2 cup oil, salt\n' +
          'Daal chawal (serves 4): 250 g masoor daal, 500 g rice, 1 onion, 2 tbsp oil, 1 tsp haldi, salt\n' +
          'Aloo anday (serves 4): 500 g potato, 4 eggs, 1 onion, 250 g tomato, 2 tbsp oil\n' +
          'Paratha omelette (serves 2): 200 g atta, 4 eggs, 1 tbsp ghee' },
      { id: 'people', label: 'People eating', type: 'number', value: '4' },
      { id: 'pantry', label: 'Already in the kitchen (one per line, left off the list)', type: 'textarea', rows: 3, value: 'salt\noil' }
    ],
    compute(v) {
      const people = L.num(v.people, 'people eating', { min: 1, max: 50, integer: true });
      const recipes = readRecipes(v.recipes);
      const rows = Array.isArray(v.plan) ? v.plan : [];
      if (rows.length > 100) L.fail('Keep the plan to 100 meals or fewer.');
      const meals = [];
      rows.forEach((r, i) => {
        const dish = str(r.dish);
        if (!dish) return;
        if (dish.length > 80) L.fail(`Meal ${i + 1}: keep the dish name under 80 characters.`);
        const day = r.day === undefined || r.day === '' ? 'Monday' : r.day, meal = r.meal === undefined || r.meal === '' ? 'Dinner' : r.meal;
        if (!DAYS.includes(day)) L.fail(`Meal ${i + 1}: choose a day of the week.`);
        if (!MEALS.includes(meal)) L.fail(`Meal ${i + 1}: choose breakfast, lunch, dinner or snack.`);
        meals.push({ day, meal, dish, row: i, recipe: recipes.get(dish.toLowerCase()) || null });
      });
      if (!meals.length) L.fail('Add at least one meal with a dish name.');
      meals.sort((a, b) => DAYS.indexOf(a.day) - DAYS.indexOf(b.day) || MEALS.indexOf(a.meal) - MEALS.indexOf(b.meal) || a.row - b.row);
      const pantry = new Set(L.lines(v.pantry).map(s => s.trim()).filter(Boolean).map(keyOf));
      const list = [];
      const skipped = new Set();
      for (const m of meals) {
        if (!m.recipe) continue;
        const scale = people / m.recipe.serves;
        for (const ing of m.recipe.ingredients) {
          if (pantry.has(ing.key)) { skipped.add(ing.name.toLowerCase()); continue; }
          let it = list.find(x => x.key === ing.key && x.unit === ing.unit);
          if (!it) { it = { name: ing.name, key: ing.key, unit: ing.unit, qty: ing.qty === null ? null : 0, dishes: new Set(), tbsp: false }; list.push(it); }
          if (ing.qty !== null) it.qty += ing.qty * scale;
          if (ing.tbsp) it.tbsp = true;
          it.dishes.add(m.recipe.name);
        }
      }
      const missing = [...new Set(meals.filter(m => !m.recipe).map(m => m.dish))];
      const lines = [`Meal plan for ${people} ${people === 1 ? 'person' : 'people'}`];
      for (const d of DAYS) {
        const dm = meals.filter(m => m.day === d);
        if (!dm.length) continue;
        lines.push('', d);
        dm.forEach(m => lines.push(`  ${m.meal}: ${m.dish}${m.recipe ? '' : ' (no recipe)'}`));
      }
      lines.push('', 'Grocery list');
      list.forEach(it => lines.push(`- ${it.qty === null ? it.name + ' (as needed)' : show(it) + ' ' + it.name}`));
      if (!list.length) lines.push('- Nothing to buy');
      const notes = ['Amounts are scaled from each recipe\'s servings to your household; whole items such as onions and eggs are rounded up.'];
      if (skipped.size) notes.push('Left off because you have them: ' + [...skipped].join(', ') + '.');
      return {
        items: [
          { label: 'Meals planned', value: `${meals.length} (${new Set(meals.map(m => m.day)).size} day${new Set(meals.map(m => m.day)).size === 1 ? '' : 's'})` },
          { label: 'Grocery items', value: String(list.length) },
          { label: 'Dishes with no recipe', value: missing.length ? missing.join(', ') + ' (add a recipe line to include it)' : 'None' },
          { label: 'Different dishes', value: String(new Set(meals.map(m => m.dish.toLowerCase())).size) }
        ],
        table: { caption: 'Grocery list', columns: ['Ingredient', 'Amount', 'For'], rows: list.map(it => [it.name, show(it), [...it.dishes].join(', ')]) },
        text: lines.join('\n'),
        note: notes.join(' ')
      };
    }
  };
  return { meta, spec, readRecipes, show };
});
