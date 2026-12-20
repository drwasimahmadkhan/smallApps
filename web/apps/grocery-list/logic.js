(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'grocery-list', name: 'Grocery List', tagline: 'Shared-format grocery list with categories',
    features: ['Type items freely: "2 kg atta", "eggs 1 dozen", "milk x2"; English and Roman Urdu names (pyaz, dahi, haldi)',
      'Sorted into store sections (vegetables, dairy, spices...) or your own "Section:" headings',
      'Same item listed twice is merged, even across g and kg or ml and litres',
      'Optional prices (@ 120 per kg, litre or piece) give an estimated bill; copy as a WhatsApp message, plain text or a checklist'] };

  const MAX_LINES = 500;
  const UNITS = {
    g: ['g', 1], gm: ['g', 1], gms: ['g', 1], gram: ['g', 1], grams: ['g', 1], kg: ['g', 1000], kgs: ['g', 1000], kilo: ['g', 1000], kilos: ['g', 1000],
    ml: ['ml', 1], l: ['ml', 1000], ltr: ['ml', 1000], litre: ['ml', 1000], litres: ['ml', 1000], liter: ['ml', 1000], liters: ['ml', 1000],
    dozen: ['count', 12], dz: ['count', 12], darjan: ['count', 12], pc: ['count', 1], pcs: ['count', 1], piece: ['count', 1], pieces: ['count', 1],
    pack: ['pack', 1], packs: ['pack', 1], packet: ['pack', 1], packets: ['pack', 1], bottle: ['bottle', 1], bottles: ['bottle', 1],
    tin: ['tin', 1], tins: ['tin', 1], can: ['tin', 1], cans: ['tin', 1], bunch: ['bunch', 1], bunches: ['bunch', 1], gaddi: ['bunch', 1],
    box: ['box', 1], boxes: ['box', 1], loaf: ['loaf', 1], loaves: ['loaf', 1], tray: ['tray', 1], trays: ['tray', 1]
  };
  const PLURAL = { box: 'boxes', bunch: 'bunches', loaf: 'loaves' };
  // Checked in this order, so "chilli powder" is a spice and "dishwash soap" is household.
  const CATEGORIES = [
    ['Personal care', 'shampoo toothpaste toothbrush razor lotion conditioner facewash pads diapers'],
    ['Household and cleaning', 'detergent surf dishwash bleach tissue tissues phenyl harpic foil matchbox garbage bin bags sponge vim'],
    ['Spices and condiments', 'powder masala salt namak haldi turmeric zeera jeera cumin ketchup vinegar sirka sauce pepper elaichi cardamom cinnamon darchini laung cloves ajwain mustard rai'],
    ['Oil and ghee', 'oil tel ghee banaspati'],
    ['Snacks and drinks', 'biscuit biscuits chips nimco juice soda drink water chocolate'],
    ['Vegetables', 'onion pyaz piyaz tomato tamatar potato aloo garlic lehsan ginger adrak chilli chillies mirch coriander dhania mint podina pudina spinach palak cabbage cauliflower gobhi gobi peas matar carrot gajar cucumber kheera lemon nimbu okra bhindi brinjal baingan capsicum shimla lettuce pumpkin kaddu radish mooli beans turnip shalgam zucchini tori'],
    ['Fruits', 'apple seb banana kela orange malta kinnow mango aam grapes angoor guava amrood pomegranate anar dates khajoor watermelon tarbooz melon strawberry pear nashpati peach aaru apricot khubani'],
    ['Meat and fish', 'chicken murgh murghi mutton beef gosht keema qeema mince fish machli prawns'],
    ['Dairy and eggs', 'milk doodh yogurt yoghurt dahi cheese butter makhan cream malai egg eggs anday anda paneer'],
    ['Bread and bakery', 'bread roti naan rusk bun buns cake sheermal'],
    ['Rice, flour and pulses', 'atta flour rice chawal daal dal lentil chana chickpea maida besan sooji suji oats pasta macaroni noodles vermicelli seviyan'],
    ['Tea, sugar and pantry', 'sugar cheeni chai tea patti coffee honey shehad jam']
  ].map(([name, words]) => [name, new Set(words.split(' '))]);
  const ORDER = ['Vegetables', 'Fruits', 'Meat and fish', 'Dairy and eggs', 'Bread and bakery', 'Rice, flour and pulses', 'Oil and ghee',
    'Spices and condiments', 'Tea, sugar and pantry', 'Snacks and drinks', 'Household and cleaning', 'Personal care', 'Other'];

  const singular = w => (/oes$/.test(w) ? w.slice(0, -2) : /[^s]s$/.test(w) && w.length > 3 ? w.slice(0, -1) : w);
  const keyOf = name => name.toLowerCase().replace(/\s+/g, ' ').split(' ').map(singular).join(' ');

  function categorise(name) {
    const words = name.toLowerCase().split(/[^a-z]+/).filter(Boolean);
    for (const [cat, set] of CATEGORIES) if (words.some(w => set.has(w) || set.has(singular(w)))) return cat;
    return 'Other';
  }

  function amount(text, label) {
    const f = /^(\d+)\/(\d+)$/.exec(text);
    const n = f ? Number(f[1]) / L.num(f[2], label, { positive: true }) : L.num(text, label);
    if (!(n > 0)) L.fail(`${L.sentence(label)} must be more than zero.`);
    if (n > 1e6) L.fail(`${L.sentence(label)} is too large.`);
    return n;
  }

  const NUM = '(\\d+(?:\\.\\d+)?|\\d+\\/\\d+)';
  const UNIT = '(' + Object.keys(UNITS).join('|') + ')';
  const LEAD = new RegExp('^' + NUM + '\\s*' + UNIT + '?\\s+(.+)$', 'i');
  const TRAIL = new RegExp('^(.+?)\\s+(?:x|×)?\\s*' + NUM + '\\s*' + UNIT + '?$', 'i');
  const TRAIL_X = new RegExp('^(.+?)\\s+(?:x|×)\\s*' + NUM + '$', 'i');
  const ONLY_AMOUNT = new RegExp('^' + NUM + '\\s*' + UNIT + '?$', 'i');

  /** One typed line -> { name, unit, qty (in base unit), price cost } or a heading. */
  function parseLine(raw, n) {
    let line = raw.trim().replace(/^(?:[-*•]\s+)/, '');
    let bought = false;
    const box = /^\[( |x|X)\]\s*/.exec(line);
    if (box) { bought = box[1] !== ' '; line = line.slice(box[0].length); }
    if (/^[^@\d][^@]*:$/.test(line)) return { heading: line.slice(0, -1).trim() };
    const lab = `Line ${n}`;
    let price = null;
    const at = /^(.*?)\s*@\s*(.*)$/.exec(line);
    let basis = null;
    if (at) {
      line = at[1];
      let p = at[2].replace(/^(rs\.?|pkr)\s*/i, '');
      const b = /^(.*?)\s*(?:\/|per\s)\s*([a-z]+)$/i.exec(p);
      if (b) {
        basis = L.own(UNITS, b[2].toLowerCase(), null);
        if (!basis) L.fail(`${lab}: a price can be per kg, litre, dozen, piece or pack, not per "${b[2]}".`);
        p = b[1];
      }
      price = L.num(p, `${lab} price after @`, { min: 0, max: 1e7 });
    }
    let name = line, qtyText = null, unitText = null, m;
    if ((m = LEAD.exec(line))) { qtyText = m[1]; unitText = m[2]; name = m[3]; }
    else if ((m = TRAIL_X.exec(line))) { name = m[1]; qtyText = m[2]; }
    else if ((m = TRAIL.exec(line))) { name = m[1]; qtyText = m[2]; unitText = m[3]; }
    name = name.trim();
    if (ONLY_AMOUNT.test(name) || (qtyText !== null && L.hasOwn(UNITS, name.toLowerCase()))) L.fail(`${lab}: type what to buy, not only an amount.`);
    if (!name) L.fail(`${lab}: type what to buy, not only an amount.`);
    if (name.length > 80) L.fail(`${lab}: keep the item name under 80 characters.`);
    const q = qtyText === null ? null : amount(qtyText, `${lab} amount`);
    const [unit, factor] = unitText ? UNITS[unitText.toLowerCase()] : (q === null ? ['none', 1] : ['count', 1]);
    const qty = q === null ? null : q * factor;
    // Prices are per kg, per litre, per dozen or per piece / pack, unless "/unit" says otherwise.
    let cost = null;
    if (price !== null) {
      let per;
      if (basis) {
        if (qty !== null && basis[0] !== unit) L.fail(`${lab}: the price is per ${basis[0] === 'g' ? 'weight' : basis[0] === 'ml' ? 'volume' : basis[0]} but the amount is not.`);
        per = basis[1];
      } else per = unitText && /^(dozen|dz|darjan)$/i.test(unitText) ? 12 : unit === 'g' || unit === 'ml' ? 1000 : 1;
      cost = (qty === null ? 1 : qty / per) * price;
    }
    return { name, key: keyOf(name), unit, qty, cost, bought };
  }

  function showAmount(it) {
    if (it.qty === null) return '';
    const q = it.qty;
    if (it.unit === 'g') return q >= 1000 ? L.fmtSmart(q / 1000, 3) + ' kg' : L.fmtSmart(q, 1) + ' g';
    if (it.unit === 'ml') return q >= 1000 ? L.fmtSmart(q / 1000, 3) + ' l' : L.fmtSmart(q, 1) + ' ml';
    if (it.unit === 'count') return L.fmtSmart(q, 2);
    return L.fmtSmart(q, 2) + ' ' + (q === 1 ? it.unit : PLURAL[it.unit] || it.unit + 's');
  }

  function buildList(text) {
    const lines = L.lines(text);
    if (lines.length > MAX_LINES) L.fail(`Keep the list to ${MAX_LINES} lines or fewer.`);
    let heading = null;
    const items = [];
    lines.forEach((raw, i) => {
      if (!raw.trim()) return;
      const p = parseLine(raw, i + 1);
      if (p.heading !== undefined) { heading = p.heading || null; return; }
      const cat = heading || categorise(p.name);
      let it = items.find(x => x.key === p.key && x.unit === p.unit && x.cat === cat && x.done === p.bought);
      if (!it) { it = { name: p.name.charAt(0).toUpperCase() + p.name.slice(1), key: p.key, unit: p.unit, cat, qty: null, cost: 0, priced: 0, lines: 0, done: p.bought }; items.push(it); }
      if (p.qty !== null) it.qty = (it.qty || 0) + p.qty;
      if (p.cost !== null) { it.cost += p.cost; it.priced++; }
      it.lines++;
    });
    items.forEach(it => { it.label = (showAmount(it) ? showAmount(it) + ' ' : '') + it.name; });
    const rank = c => (ORDER.indexOf(c) < 0 ? -1 : ORDER.indexOf(c));
    const cats = [...new Set(items.map(i => i.cat))].sort((a, b) => rank(a) - rank(b));
    return { items, cats };
  }

  const FORMATS = { whatsapp: 'WhatsApp message (bold sections)', plain: 'Plain text', checklist: 'Checklist with [ ] boxes' };

  const spec = {
    inputs: [
      { id: 'list', label: 'Your list (one item per line; a line like "Dairy:" starts your own section; @ price is per kg, litre or piece)', type: 'textarea', rows: 12, wide: true,
        value: '2 kg atta @ 120\npyaz 1 kg @ 200\n1 kg tomatoes @ 160\n500 g tomato @ 160\neggs 1 dozen @ 360\nmilk 2 l @ 220\n500 g chicken @ 700\ndahi 1 kg @ 240\nhaldi\nsurf 1 pack @ 450\nbread' },
      { id: 'format', label: 'Copy as', type: 'select', value: 'whatsapp', options: Object.keys(FORMATS).map(k => ({ value: k, label: FORMATS[k] })) },
      { id: 'currency', label: 'Currency label', type: 'text', value: 'Rs' },
      { id: 'hideBought', label: 'Leave out items marked bought with [x]', type: 'checkbox', value: false }
    ],
    compute(v) {
      L.choice(FORMATS, v.format || 'whatsapp', 'format');
      const cur = String(v.currency === undefined ? '' : v.currency).trim();
      if (cur.length > 5) L.fail('Keep the currency label to 5 characters or fewer, like Rs or PKR.');
      const { items, cats } = buildList(v.list);
      if (!items.length) L.fail('Type at least one item, one per line.');
      const shown = v.hideBought ? items.filter(i => !i.done) : items;
      const priced = items.filter(i => i.priced);
      const total = L.sum(priced.filter(i => !i.done).map(i => i.cost));
      const partial = items.some(i => !i.done && i.priced < i.lines);
      const money = n => (cur ? cur + ' ' : '') + L.fmt(n, 0);
      const open = items.filter(i => !i.done).length;
      const out = [];
      const head = `Grocery list (${open} item${open === 1 ? '' : 's'} to buy${priced.length ? ', about ' + money(total) : ''})`;
      out.push(v.format === 'whatsapp' ? `*${head}*` : head);
      for (const c of cats) {
        const list = shown.filter(i => i.cat === c);
        if (!list.length) continue;
        out.push('', v.format === 'whatsapp' ? `*${c}*` : v.format === 'plain' ? c.toUpperCase() : c);
        for (const i of list) {
          if (v.format === 'checklist') out.push(`[${i.done ? 'x' : ' '}] ${i.label}`);
          else out.push(`- ${i.label}${i.done ? ' (bought)' : ''}`);
        }
      }
      const merged = items.filter(i => i.lines > 1).length;
      return {
        items: [
          { label: 'Items to buy', value: `${open} of ${items.length}` },
          { label: 'Sections', value: String(cats.length) },
          { label: 'Estimated bill', value: priced.length ? money(total) + (partial ? ' (some items have no price)' : '') : 'Add @ prices to estimate' },
          { label: 'Merged duplicates', value: merged ? `${merged} item${merged === 1 ? '' : 's'} listed more than once` : 'None' }
        ],
        text: out.join('\n'),
        table: { caption: 'By section', columns: ['Section', 'Item', 'Estimated cost', 'Bought'],
          rows: cats.flatMap(c => items.filter(i => i.cat === c).map(i => [c, i.label, i.priced ? money(i.cost) + (i.priced < i.lines ? ' (part)' : '') : '—', i.done ? 'Yes' : 'No'])) },
        note: 'Prices after @ are per kg (for g and kg), per litre (for ml and l), per dozen, or per piece or pack. Mark bought items with [x] at the start of the line. Unknown items go to "Other": add a line such as "Frozen:" above them to make your own section.'
      };
    }
  };
  return { meta, spec, parseLine, buildList, categorise };
});
