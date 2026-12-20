(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'lean-canvas', name: 'Lean Canvas', tagline: 'One-page startup plan',
    features: ['The nine Lean Canvas blocks, numbered in the order to fill them', 'Existing alternatives, early adopters and a high-level concept under their blocks',
      'Break-even customers per month from your costs and price', 'Tips when a block breaks the canvas rules (more than 3 problems, a long value proposition)',
      'Prints as a one-page grid (landscape) or a list'] };

  // [key, title, sub-key, sub-title] in Ash Maurya's fill order.
  const BLOCKS = [
    ['problem', 'Problem', 'alternatives', 'Existing alternatives'],
    ['segments', 'Customer Segments', 'adopters', 'Early adopters'],
    ['uvp', 'Unique Value Proposition', 'concept', 'High-level concept'],
    ['solution', 'Solution'], ['channels', 'Channels'], ['revenue', 'Revenue Streams'],
    ['costs', 'Cost Structure'], ['metrics', 'Key Metrics'], ['advantage', 'Unfair Advantage']
  ];
  const TITLE = {};
  BLOCKS.forEach(b => { TITLE[b[0]] = b[1]; if (b[2]) TITLE[b[2]] = b[3]; });
  const LAYOUTS = { grid: 'One-page grid (print landscape)', list: 'List, block by block' };
  const str = x => String(x === undefined || x === null ? '' : x).trim();

  function points(text, name) {
    const out = String(text === undefined || text === null ? '' : text).split(/\r?\n/).map(s => s.trim().replace(/^([-*•]|\d+[.)])\s*/, '').replace(/\s+/g, ' ')).filter(Boolean);
    if (out.length > 8) L.fail(`${name}: keep it to 8 points or fewer (the canvas is one page).`);
    out.forEach((p, i) => { if (p.length > 150) L.fail(`${name}, point ${i + 1}: keep each point under 150 characters.`); });
    return out;
  }

  function wrap(text, width) {
    const out = [];
    let line = '';
    for (let w of String(text).split(' ').filter(Boolean)) {
      while (w.length > width) { if (line) { out.push(line); line = ''; } out.push(w.slice(0, width)); w = w.slice(width); }
      if (!w) continue;
      if (!line) line = w;
      else if (line.length + 1 + w.length <= width) line += ' ' + w;
      else { out.push(line); line = w; }
    }
    if (line) out.push(line);
    return out.length ? out : [''];
  }

  /** Lines of a block `width` characters wide, with its sub-block (if any) under it. */
  function cell(b, key, width) {
    const block = BLOCKS.find(x => x[0] === key);
    const out = wrap(`${BLOCKS.indexOf(block) + 1}. ${TITLE[key]}`.toUpperCase(), width);
    const list = (k, empty) => { if (!b[k].length && empty) out.push('(empty)'); for (const p of b[k]) wrap(p, width - 2).forEach((l, i) => out.push((i ? '  ' : '- ') + l)); };
    list(key, true);
    if (block[2] && b[block[2]].length) { out.push(...wrap(block[3] + ':', width)); list(block[2], false); }
    return out;
  }

  function row(columns, widths) {
    const h = Math.max(...columns.map(c => c.length));
    const lines = [];
    for (let i = 0; i < h; i++) lines.push('|' + columns.map((c, j) => ' ' + (c[i] || '').padEnd(widths[j] - 2) + ' ').join('|') + '|');
    return lines;
  }

  function grid(b, total) {
    const w = Math.floor((total - 6) / 5);
    const one = k => cell(b, k, w - 2);
    const stack = (k1, k2) => one(k1).concat(['-'.repeat(w - 2)], one(k2));
    const top = row([one('problem'), stack('solution', 'metrics'), one('uvp'), stack('advantage', 'channels'), one('segments')], [w, w, w, w, w]);
    const a = Math.floor((5 * w + 3) / 2), c = 5 * w + 3 - a;
    const bottom = row([cell(b, 'costs', a - 2), cell(b, 'revenue', c - 2)], [a, c]);
    const rule = '+' + '-'.repeat(5 * w + 4) + '+';
    return [rule].concat(top, [rule], bottom, [rule]);
  }

  /** Customers needed each month to cover fixed costs: fixed / (price - cost per customer), rounded up. */
  function breakEven(fixed, price, variable) {
    const margin = price - variable;
    if (margin <= 0) L.fail('The price per customer must be more than the cost per customer, or every sale loses money.');
    return { margin, customers: Math.max(0, Math.ceil(fixed / margin - 1e-9)) };
  }

  function build(v) {
    const name = str(v.name);
    if (!name) L.fail('Name the startup or idea.');
    if (name.length > 80) L.fail('Keep the name under 80 characters.');
    L.choice(LAYOUTS, v.layout, 'layout');
    const width = L.num(str(v.width) || '130', 'Grid width', { integer: true, min: 100, max: 220 });
    const b = {};
    for (const k of Object.keys(TITLE)) b[k] = points(v[k], TITLE[k]);
    if (!BLOCKS.some(x => b[x[0]].length)) L.fail('Fill at least one block, starting with the problem.');
    let money = null;
    const given = ['fixed', 'price', 'variable'].filter(k => str(v[k]) !== '');
    if (given.length) {
      if (str(v.fixed) === '' || str(v.price) === '') L.fail('For break-even, fill in both the monthly fixed costs and the price per customer.');
      const fixed = L.num(v.fixed, 'Monthly fixed costs', { min: 0, max: 1e11 });
      const price = L.num(v.price, 'Price per customer per month', { positive: true, max: 1e9 });
      const variable = str(v.variable) === '' ? 0 : L.num(v.variable, 'Cost per customer per month', { min: 0, max: 1e9 });
      money = Object.assign({ fixed, price, variable }, breakEven(fixed, price, variable));
    }
    const tips = [];
    if (b.problem.length > 3) tips.push('List only the top 1 to 3 problems.');
    if (b.uvp.length > 1 || (b.uvp[0] && b.uvp[0].split(' ').length > 20)) tips.push('Keep the unique value proposition to one short sentence.');
    if (b.segments.length && !b.adopters.length) tips.push('Name your early adopters: the customers who need this most, first.');
    if (b.problem.length && !b.alternatives.length) tips.push('Write how people solve the problem today (existing alternatives).');
    if (b.solution.length > b.problem.length && b.problem.length) tips.push('Keep one simple solution per problem; more features can wait.');
    return { name, b, width, money, tips };
  }

  const spec = {
    inputs: [
      { id: 'name', label: 'Startup or idea', type: 'text', value: 'TutorDoor: home tutors for O and A Levels, Lahore', wide: true },
      { id: 'problem', label: '1. Problem (top 1 to 3)', type: 'textarea', rows: 3, value: 'Parents cannot judge if a tutor is any good\nGood tutors are booked out by word of mouth', help: 'One point per line.' },
      { id: 'alternatives', label: 'Existing alternatives', type: 'textarea', rows: 2, value: 'Asking relatives\nAcademies with big batches' },
      { id: 'segments', label: '2. Customer Segments', type: 'textarea', rows: 2, value: 'Parents of O and A Level students in Lahore' },
      { id: 'adopters', label: 'Early adopters', type: 'textarea', rows: 2, value: 'Parents in DHA and Gulberg with a child failing one subject' },
      { id: 'uvp', label: '3. Unique Value Proposition (one sentence)', type: 'textarea', rows: 2, value: 'Vetted tutors with past results, trial class free' },
      { id: 'concept', label: 'High-level concept (X for Y)', type: 'text', value: 'Careem for home tuition' },
      { id: 'solution', label: '4. Solution', type: 'textarea', rows: 2, value: 'Tutor profiles with checked results\nBook a trial on WhatsApp' },
      { id: 'channels', label: '5. Channels', type: 'textarea', rows: 2, value: 'School parent groups\nFacebook ads to parents' },
      { id: 'revenue', label: '6. Revenue Streams', type: 'textarea', rows: 2, value: '20% commission on monthly tuition fee' },
      { id: 'costs', label: '7. Cost Structure', type: 'textarea', rows: 2, value: 'Two staff for tutor checks\nAds\nOffice rent' },
      { id: 'metrics', label: '8. Key Metrics', type: 'textarea', rows: 2, value: 'Trial classes booked per week\nTrials that turn into monthly tuition' },
      { id: 'advantage', label: '9. Unfair Advantage (leave blank if none yet)', type: 'textarea', rows: 2, value: '' },
      { id: 'fixed', label: 'Monthly fixed costs (Rs, optional)', type: 'number', value: '150,000' },
      { id: 'price', label: 'What you earn per customer per month (Rs)', type: 'number', value: '3,000' },
      { id: 'variable', label: 'Cost per customer per month (Rs)', type: 'number', value: '500' },
      { id: 'layout', label: 'Layout', type: 'select', value: 'grid', options: Object.keys(LAYOUTS).map(k => ({ value: k, label: LAYOUTS[k] })) },
      { id: 'width', label: 'Grid width, at most (characters, 100 to 220)', type: 'number', value: '130' }
    ],
    compute(v) {
      const c = build(v);
      const filled = BLOCKS.filter(x => c.b[x[0]].length);
      const items = [{ label: 'Blocks filled', value: `${filled.length} of 9` + (filled.length < 9 ? ` (empty: ${BLOCKS.filter(x => !c.b[x[0]].length).map(x => x[1]).join(', ')})` : '') }];
      if (c.money) {
        items.push({ label: 'Break-even customers per month', value: `${L.fmtLakh(c.money.customers, 0)} (Rs ${L.fmtLakh(c.money.fixed, 0)} ÷ Rs ${L.fmtLakh(c.money.margin, 2)} kept per customer)` });
        items.push({ label: 'Revenue at break-even', value: 'Rs ' + L.fmtLakh(c.money.customers * c.money.price, 0) + ' a month' });
      }
      items.push({ label: 'Tips', value: c.tips.length ? c.tips.join(' ') : 'No problems spotted: now test the riskiest block with real customers.' });
      const body = v.layout === 'grid' ? grid(c.b, c.width) : [].concat(...BLOCKS.map(x => cell(c.b, x[0], 80).concat(['']))).slice(0, -1);
      if (c.money) body.push('', `Break-even: ${L.fmtLakh(c.money.customers, 0)} customers a month (fixed costs Rs ${L.fmtLakh(c.money.fixed, 0)}, Rs ${L.fmtLakh(c.money.margin, 2)} kept per customer).`);
      const rows = [];
      BLOCKS.forEach((x, i) => {
        for (const k of [x[0], x[2]].filter(Boolean)) for (const p of c.b[k]) rows.push([i + 1, TITLE[k], p]);
      });
      return {
        items,
        table: { caption: 'All points', columns: ['#', 'Block', 'Point'], rows: rows.length ? rows : [['—', '—', '—']] },
        text: [`LEAN CANVAS: ${c.name}`, ''].concat(body).join('\n'), filename: 'lean-canvas.txt',
        note: 'Break-even counts monthly fixed costs only and assumes every customer pays the same. Your figures are your own estimates.'
      };
    }
  };
  return { meta, spec, breakEven, wrap, grid, build };
});
