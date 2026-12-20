(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'cooking-measurement-converter', name: 'Cooking Measurement Converter', tagline: 'Cups, spoons and grams by ingredient',
    features: ['Cups, tablespoons and teaspoons to grams and back', 'Weights for flour, atta, sugar, butter, rice, besan and more', 'US or metric cups and spoons', 'Type amounts like 1 1/2 or ¾'] };

  const US_CUP_ML = 236.5882365;
  // Grams in one level US cup (236.6 ml), from the King Arthur Baking weight chart and USDA FoodData Central.
  const INGREDIENTS = {
    water: { label: 'Water', gPerCup: US_CUP_ML },
    milk: { label: 'Milk', gPerCup: 244 },
    oil: { label: 'Cooking oil', gPerCup: 218 },
    ghee: { label: 'Ghee (melted)', gPerCup: 205 },
    butter: { label: 'Butter', gPerCup: 227 },
    yogurt: { label: 'Yogurt (dahi)', gPerCup: 245 },
    honey: { label: 'Honey', gPerCup: 336 },
    flour: { label: 'Plain flour (maida), spooned and levelled', gPerCup: 120 },
    atta: { label: 'Whole wheat flour (atta)', gPerCup: 113 },
    besan: { label: 'Gram flour (besan)', gPerCup: 92 },
    sugar: { label: 'Sugar (white)', gPerCup: 200 },
    brown: { label: 'Brown sugar, packed', gPerCup: 213 },
    icing: { label: 'Icing sugar', gPerCup: 113 },
    rice: { label: 'Rice, uncooked', gPerCup: 185 },
    oats: { label: 'Rolled oats', gPerCup: 89 },
    cocoa: { label: 'Cocoa powder', gPerCup: 84 },
    salt: { label: 'Table salt', gPerCup: 292 }
  };
  const SYSTEMS = { us: { cup: US_CUP_ML, tbsp: US_CUP_ML / 16, tsp: US_CUP_ML / 48 }, metric: { cup: 250, tbsp: 15, tsp: 5 } };
  // Units: kind 'v' is volume in ml, 'w' is weight in grams.
  function units(sys) {
    return {
      cup: { label: 'Cups', kind: 'v', size: sys.cup }, tbsp: { label: 'Tablespoons', kind: 'v', size: sys.tbsp }, tsp: { label: 'Teaspoons', kind: 'v', size: sys.tsp },
      ml: { label: 'Millilitres (ml)', kind: 'v', size: 1 }, l: { label: 'Litres', kind: 'v', size: 1000 },
      g: { label: 'Grams (g)', kind: 'w', size: 1 }, kg: { label: 'Kilograms', kind: 'w', size: 1000 },
      oz: { label: 'Ounces (weight)', kind: 'w', size: 28.349523125 }, lb: { label: 'Pounds', kind: 'w', size: 453.59237 }
    };
  }
  const VULGAR = { '½': '1/2', '¼': '1/4', '¾': '3/4', '⅓': '1/3', '⅔': '2/3', '⅛': '1/8', '⅜': '3/8', '⅝': '5/8', '⅞': '7/8' };

  /** Read "1.5", "3/4", "1 1/2", "1½" or "2 ¾" as a number. */
  function parseAmount(text) {
    let s = String(text === undefined || text === null ? '' : text).trim();
    s = s.replace(/(\d)\s*([½¼¾⅓⅔⅛⅜⅝⅞])/g, '$1 $2').replace(/[½¼¾⅓⅔⅛⅜⅝⅞]/g, c => VULGAR[c]);
    let m = /^(\d+)\s+(\d+)\s*\/\s*(\d+)$/.exec(s);
    if (m) {
      if (+m[3] === 0) L.fail('A fraction cannot have 0 at the bottom.');
      return +m[1] + +m[2] / +m[3];
    }
    m = /^(\d+)\s*\/\s*(\d+)$/.exec(s);
    if (m) {
      if (+m[2] === 0) L.fail('A fraction cannot have 0 at the bottom.');
      return +m[1] / +m[2];
    }
    return L.num(s, 'Amount');
  }

  /** Nearest kitchen fraction (eighths or thirds) as text, like "1 ½" or "⅓"; '' when not close to one. */
  function kitchen(x) {
    const KINDS = [[8, ['', '⅛', '¼', '⅜', '½', '⅝', '¾', '⅞'], 0.25], [3, ['', '⅓', '⅔'], 0.1]];
    let best = null;
    for (const [d, FR, tol] of KINDS) {
      const n = Math.round(x * d);
      if (n === 0 || Math.abs(x * d - n) > tol) continue;
      const err = Math.abs(x - n / d);
      if (!best || err < best.err) best = { err, whole: Math.floor(n / d), frac: FR[n % d] };
    }
    if (!best) return '';
    return (best.whole ? String(best.whole) + (best.frac ? ' ' : '') : '') + best.frac;
  }

  /** Convert an amount of one ingredient to every unit. */
  function convert(amount, from, ingredient, system) {
    const ing = L.choice(INGREDIENTS, ingredient, 'ingredient');
    const U = units(L.choice(SYSTEMS, system, 'cup and spoon size'));
    const f = L.choice(U, from, 'unit to convert from');
    const density = ing.gPerCup / US_CUP_ML; // grams per ml
    const grams = f.kind === 'w' ? amount * f.size : amount * f.size * density;
    const ml = grams / density;
    const out = {};
    for (const id of Object.keys(U)) out[id] = U[id].kind === 'w' ? grams / U[id].size : ml / U[id].size;
    return out;
  }

  const show = (x, unit) => L.fmtSmart(x, x >= 100 ? 0 : x >= 10 ? 1 : 2) + (unit === 'cup' || unit === 'tbsp' || unit === 'tsp' ? (kitchen(x) && kitchen(x) !== L.fmtSmart(x, 2) ? ` (about ${kitchen(x)})` : '') : '');

  const spec = {
    inputs: [
      { id: 'amount', label: 'Amount', type: 'text', value: '2', placeholder: 'e.g. 1 1/2 or 250' },
      { id: 'from', label: 'Unit', type: 'select', value: 'cup', options: Object.entries(units(SYSTEMS.us)).map(([k, u]) => ({ value: k, label: u.label })) },
      { id: 'ingredient', label: 'Ingredient', type: 'select', value: 'flour', options: Object.keys(INGREDIENTS).map(k => ({ value: k, label: INGREDIENTS[k].label })) },
      { id: 'system', label: 'Cup and spoon size', type: 'select', value: 'us', options: [{ value: 'us', label: 'US (cup 236.6 ml, tbsp 14.8 ml)' }, { value: 'metric', label: 'Metric (cup 250 ml, tbsp 15 ml)' }] }
    ],
    compute(v) {
      const amount = parseAmount(v.amount);
      if (!(amount > 0)) L.fail('Amount must be greater than 0.');
      if (amount > 100000) L.fail('Amount must be at most 100,000.');
      const out = convert(amount, v.from, v.ingredient, v.system);
      if (out.g > 1e6) L.fail('That is more than 1,000 kg. Please check the amount and unit.');
      const U = units(SYSTEMS[v.system]);
      const ing = INGREDIENTS[v.ingredient];
      return {
        items: [
          { label: 'Grams', value: show(out.g, 'g') + ' g', highlight: true },
          { label: 'Cups', value: show(out.cup, 'cup') },
          { label: 'Tablespoons', value: show(out.tbsp, 'tbsp') },
          { label: 'Teaspoons', value: show(out.tsp, 'tsp') },
          { label: 'Millilitres', value: show(out.ml, 'ml') + ' ml' }
        ],
        table: { caption: `${ing.label}: every unit`, columns: ['Unit', 'Amount'], rows: Object.keys(U).map(k => [U[k].label, show(out[k], k)]) },
        note: `1 level US cup of ${ing.label.toLowerCase()} weighs about ${L.fmtSmart(ing.gPerCup, 1)} g. Weights are averages for level, spooned measures; packing or sifting changes them, so use a scale for baking when you can.`
      };
    }
  };
  return { meta, spec, convert, parseAmount, kitchen, INGREDIENTS };
});
