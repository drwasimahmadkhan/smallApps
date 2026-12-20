(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'recipe-box', name: 'Recipe Box', tagline: 'Save and search family recipes',
    features: ['Recipes kept in your browser as plain text you can copy anywhere', 'Search by name, tag, ingredient or method', 'See what you can cook with what is in the kitchen', 'Scale ingredient amounts to any number of servings']
  };

  const UNICODE_FRACTIONS = { '½': 0.5, '⅓': 1 / 3, '⅔': 2 / 3, '¼': 0.25, '¾': 0.75, '⅛': 0.125 };
  const MAX_TEXT = 300000;

  /** Split the text into recipes. Each starts with a line "# Name". */
  function parseRecipes(text) {
    const s = String(text || '');
    if (s.length > MAX_TEXT) L.fail('The recipe text is too long (more than 300,000 characters).');
    const out = [];
    let cur = null;
    L.lines(s).forEach((raw, i) => {
      const line = raw.trim();
      const h = /^#+\s*(.*)$/.exec(line);
      if (h) {
        if (!h[1].trim()) L.fail(`Line ${i + 1}: a recipe heading needs a name after #.`);
        cur = { name: h[1].trim(), serves: null, time: '', tags: [], ingredients: [], method: [] };
        out.push(cur);
        return;
      }
      if (!line) return;
      if (!cur) L.fail(`Line ${i + 1}: start each recipe with a heading line like "# Chicken Karahi".`);
      const kv = /^(serves|servings|time|tags)\s*:\s*(.*)$/i.exec(line);
      if (kv) {
        const k = kv[1].toLowerCase();
        if (k === 'time') cur.time = kv[2].trim();
        else if (k === 'tags') cur.tags = kv[2].split(',').map(t => t.trim().toLowerCase()).filter(Boolean);
        else cur.serves = L.num(kv[2], `Serves in "${cur.name}"`, { min: 1, max: 1000, integer: true });
        return;
      }
      if (/^[-*•]\s*/.test(line)) { const ing = line.replace(/^[-*•]\s*/, ''); if (ing) cur.ingredients.push(ing); return; }
      cur.method.push(line);
    });
    if (out.length > 500) L.fail('Keep at most 500 recipes in the box.');
    const seen = new Set();
    for (const r of out) {
      const k = r.name.toLowerCase();
      if (seen.has(k)) L.fail(`Two recipes are called "${r.name}". Give each recipe its own name.`);
      seen.add(k);
    }
    return out;
  }

  /** Read a leading amount: "1 1/2", "1/2", "1.5", "½", "1½", "2-3". Returns { values, rest } or null. */
  function leadingAmount(line) {
    const one = '(\\d+(?:\\.\\d+)?\\s+\\d+\\/\\d+|\\d+\\/\\d+|\\d+(?:\\.\\d+)?[½⅓⅔¼¾⅛]?|[½⅓⅔¼¾⅛])';
    const m = new RegExp('^' + one + '(?:\\s*(?:-|–|to)\\s*' + one + ')?(?=\\s|$)').exec(line);
    if (!m) return null;
    const val = t => {
      let x = 0;
      t.trim().split(/\s+/).forEach(p => {
        if (p.includes('/')) { const [a, b] = p.split('/').map(Number); if (b === 0) L.fail(`"${line}" has an amount divided by zero.`); x += a / b; }
        else if (UNICODE_FRACTIONS[p.slice(-1)] !== undefined) x += (p.length > 1 ? Number(p.slice(0, -1)) : 0) + UNICODE_FRACTIONS[p.slice(-1)];
        else x += Number(p);
      });
      return x;
    };
    return { values: [val(m[1])].concat(m[2] ? [val(m[2])] : []), rest: line.slice(m[0].length) };
  }

  /** 1.5 -> "1 1/2", 0.333 -> "1/3", 2.4 -> "2.4". */
  function niceAmount(x) {
    const whole = Math.floor(x + 1e-9), frac = x - whole;
    const fr = [[0, ''], [0.25, '1/4'], [1 / 3, '1/3'], [0.5, '1/2'], [2 / 3, '2/3'], [0.75, '3/4'], [1, '']];
    for (const [f, t] of fr) {
      if (Math.abs(frac - f) < 0.01) {
        const w = f === 1 ? whole + 1 : whole;
        return t ? (w ? `${w} ${t}` : t) : String(w);
      }
    }
    return L.fmtSmart(x, 2);
  }

  function scaleLine(line, factor) {
    if (factor === 1) return line;
    const a = leadingAmount(line);
    if (!a) return line;
    return a.values.map(x => niceAmount(x * factor)).join('-') + a.rest;
  }

  const UNIT = /^(cups?|tsp|tbsp|teaspoons?|tablespoons?|kg|g|grams?|ml|l|litres?|liters?|pinch(es)?|cloves?|pieces?|pcs|packets?|tins?|cans?)\.?(\s+of)?\s+/i;
  /** "1/2 cup oil" -> "oil", for the shopping list of missing items. */
  function itemName(line) { const a = leadingAmount(line); const rest = (a ? a.rest : line).trim(); return a ? rest.replace(UNIT, '') : rest; }

  function words(text) { return String(text || '').toLowerCase().split(/[,\n]+/).map(s => s.trim()).filter(Boolean); }
  function esc(s) { return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'); }
  /** "tomato" matches "4 tomatoes" and "Tomato paste" but not "potato". */
  function mentions(text, word) { return new RegExp('(^|[^a-z])' + esc(word), 'i').test(text); }

  const SAMPLE = `# Chicken Karahi
Serves: 4
Time: 45 min
Tags: dinner, chicken
- 1 kg chicken
- 4 tomatoes
- 1/2 cup oil
- 1 1/2 tsp salt
- 1 tbsp ginger garlic paste
- 4 green chillies
Fry chicken in oil until it changes colour.
Add tomatoes, salt and ginger garlic paste and cook on high heat until the oil separates.
Finish with green chillies.

# Masoor Daal
Serves: 4
Time: 30 min
Tags: dinner, vegetarian
- 1 cup red lentils
- 3 cups water
- 1 onion
- 1 tsp salt
- 1/2 tsp turmeric
Boil lentils with water, salt and turmeric until soft.
Fry the sliced onion and pour over the daal.

# Aloo Paratha
Serves: 2
Time: 40 min
Tags: breakfast, vegetarian
- 2 cups flour
- 3 potatoes
- 1 tsp salt
- 2 tbsp ghee
Boil and mash the potatoes with salt.
Fill rolled dough with potato, roll again and cook with ghee on a tawa.`;

  const spec = {
    inputs: [
      { id: 'recipes', label: 'Your recipes', type: 'textarea', rows: 16, wide: true, value: SAMPLE,
        help: 'Start each recipe with "# Name". Optional lines "Serves: 4", "Time: 45 min", "Tags: dinner, chicken". Ingredients start with "- ". Other lines are the method.' },
      { id: 'search', label: 'Search (words, comma separated)', type: 'text', value: '', placeholder: 'chicken, dinner' },
      { id: 'have', label: 'Ingredients I have (comma separated)', type: 'text', value: '', placeholder: 'lentils, onion, salt' },
      { id: 'open', label: 'Recipe to show in full (blank = top match)', type: 'text', value: '' },
      { id: 'servings', label: 'Scale to this many servings (blank = as written)', type: 'number', value: '' }
    ],
    compute(v) {
      const all = parseRecipes(v.recipes);
      if (!all.length) L.fail('Add at least one recipe, starting with a line like "# Chicken Karahi".');
      const terms = words(v.search), have = words(v.have);
      if (terms.length > 20 || have.length > 100) L.fail('Use at most 20 search words and 100 ingredients you have.');
      const found = all.filter(r => {
        const hay = [r.name, r.tags.join(' '), r.ingredients.join('\n'), r.method.join('\n')].join('\n');
        return terms.every(t => mentions(hay, t));
      }).map(r => {
        const got = r.ingredients.filter(i => have.some(h => mentions(i, h)));
        const missing = r.ingredients.filter(i => !got.includes(i)).map(itemName);
        const nameHit = terms.filter(t => mentions(r.name, t)).length;
        return { r, got: got.length, missing, nameHit };
      });
      if (have.length) found.sort((a, b) => a.missing.length - b.missing.length || b.got - a.got || a.r.name.localeCompare(b.r.name));
      else found.sort((a, b) => b.nameHit - a.nameHit || a.r.name.localeCompare(b.r.name));
      const want = String(v.open || '').trim().toLowerCase();
      let pick = null;
      if (want) {
        pick = all.find(r => r.name.toLowerCase() === want) || all.find(r => r.name.toLowerCase().includes(want));
        if (!pick) L.fail(`No recipe is called "${String(v.open).trim()}".`);
      } else if (found.length) pick = found[0].r;
      const servings = String(v.servings === undefined ? '' : v.servings).trim() === '' ? null : L.num(v.servings, 'servings', { min: 1, max: 500, integer: true });
      let text = 'No recipe matches your search. Try fewer words.';
      if (pick) {
        if (servings !== null && pick.serves === null) L.fail(`"${pick.name}" has no "Serves:" line, so it cannot be scaled. Add one, like "Serves: 4".`);
        const factor = servings === null ? 1 : servings / pick.serves;
        text = [pick.name.toUpperCase(),
          (pick.serves !== null ? `Serves ${servings === null ? pick.serves : servings}` + (factor !== 1 ? ` (scaled from ${pick.serves})` : '') : '') + (pick.time ? (pick.serves !== null ? ' · ' : '') + pick.time : ''),
          '', 'Ingredients:'].concat(pick.ingredients.length ? pick.ingredients.map(i => '- ' + scaleLine(i, factor)) : ['(none listed)'],
          ['', 'Method:'], pick.method.length ? pick.method.map((m, i) => `${i + 1}. ${m}`) : ['(none written)']).join('\n');
      }
      const items = [
        { label: 'Recipes in your box', value: String(all.length) },
        { label: terms.length ? 'Recipes matching your search' : 'Recipes listed', value: String(found.length) },
        { label: 'Showing in full', value: pick ? pick.name : '—' }
      ];
      if (have.length) {
        const ready = found.filter(f => f.missing.length === 0 && f.r.ingredients.length);
        items.push({ label: 'You can cook now', value: ready.length ? ready.map(f => f.r.name).join(', ') : 'Nothing yet without shopping' });
      }
      const cols = ['Recipe', 'Serves', 'Time', 'Tags'].concat(have.length ? ['You have', 'Missing'] : ['Ingredients']);
      const rows = found.map(f => [f.r.name, f.r.serves === null ? '—' : String(f.r.serves), f.r.time || '—', f.r.tags.join(', ') || '—']
        .concat(have.length ? [`${f.got} of ${f.r.ingredients.length}`, f.missing.join(', ') || 'Nothing'] : [String(f.r.ingredients.length)]));
      return { items, text, filename: (pick ? pick.name.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'recipe' : 'recipe') + '.txt',
        table: { caption: 'Recipes', columns: cols, rows: rows.length ? rows : [['No match'].concat(cols.slice(1).map(() => '—'))] },
        note: 'Your recipes are saved in this browser only. Copy the text box somewhere safe to keep a backup.' };
    }
  };
  return { meta, spec, itemName, parseRecipes, leadingAmount, niceAmount, scaleLine };
});
