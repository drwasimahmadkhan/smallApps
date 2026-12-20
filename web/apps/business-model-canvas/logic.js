(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'business-model-canvas', name: 'Business Model Canvas', tagline: 'Fill the nine blocks and print',
    features: ['All nine blocks, one point per line', 'Prints as the familiar canvas grid (landscape) or as a simple list', 'Shows which blocks are still empty and a question to help fill each one',
      'Suggests the next block to fill, starting from your customers', 'Download the canvas as text, or the points as CSV'] };

  // Blocks in the order they are usually filled: customers first, then how you reach and earn from them, then what it takes.
  const BLOCKS = [
    ['segments', 'Customer Segments', 'Who are you creating value for? Who are the most important customers?'],
    ['value', 'Value Propositions', 'What problem do you solve, and why would customers pick you?'],
    ['channels', 'Channels', 'How do customers find you, buy from you and get what they bought?'],
    ['relationships', 'Customer Relationships', 'How do you win, keep and grow customers (personal help, self-service, community)?'],
    ['revenue', 'Revenue Streams', 'What do customers pay for, how, and how much?'],
    ['resources', 'Key Resources', 'What people, equipment, money or rights does the business need?'],
    ['activities', 'Key Activities', 'What must you do every day or week to deliver the value?'],
    ['partners', 'Key Partners', 'Which suppliers or partners do you rely on, and for what?'],
    ['costs', 'Cost Structure', 'What are the biggest costs, and which are fixed or variable?']
  ];
  const NAME = Object.fromEntries(BLOCKS.map(b => [b[0], b[1]]));
  const LAYOUTS = { grid: 'Canvas grid (print landscape)', list: 'List, block by block' };

  function points(text, name) {
    const out = String(text === undefined || text === null ? '' : text).split(/\r?\n/).map(s => s.trim().replace(/^([-*•]|\d+[.)])\s*/, '').replace(/\s+/g, ' ')).filter(Boolean);
    if (out.length > 10) L.fail(`${name}: keep it to 10 points or fewer (a canvas shows the essentials).`);
    out.forEach((p, i) => { if (p.length > 150) L.fail(`${name}, point ${i + 1}: keep each point under 150 characters.`); });
    return out;
  }

  /** Greedy word wrap to `width` characters; a word longer than the width is split. */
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

  /** Lines of one cell `width` characters wide: an upper-case heading, then "- point" with wrapped lines indented. */
  function cell(key, list, width) {
    const out = wrap(NAME[key].toUpperCase(), width);
    if (!list.length) out.push('(empty)');
    for (const p of list) wrap(p, width - 2).forEach((l, i) => out.push((i ? '  ' : '- ') + l));
    return out;
  }

  function row(columns, widths) {
    const h = Math.max(...columns.map(c => c.length));
    const lines = [];
    for (let i = 0; i < h; i++) lines.push('|' + columns.map((c, j) => ' ' + (c[i] || '').padEnd(widths[j] - 2) + ' ').join('|') + '|');
    return lines;
  }

  /** The canvas as a text grid exactly `total` characters wide (5 columns on top, 2 below). */
  function grid(b, total) {
    const w = Math.floor((total - 6) / 5);
    const one = k => cell(k, b[k], w - 2);
    const stack = (k1, k2) => one(k1).concat(['-'.repeat(w - 2)], one(k2));
    const top = row([one('partners'), stack('activities', 'resources'), one('value'), stack('relationships', 'channels'), one('segments')], [w, w, w, w, w]);
    const a = Math.floor((5 * w + 3) / 2), c = 5 * w + 3 - a;
    const bottom = row([cell('costs', b.costs, a - 2), cell('revenue', b.revenue, c - 2)], [a, c]);
    const rule = '+' + '-'.repeat(5 * w + 4) + '+';
    return [rule].concat(top, [rule], bottom, [rule]);
  }

  function build(v) {
    const name = String(v.name === undefined || v.name === null ? '' : v.name).trim();
    if (!name) L.fail('Name the business or idea.');
    if (name.length > 80) L.fail('Keep the name under 80 characters.');
    L.choice(LAYOUTS, v.layout, 'layout');
    const width = L.num(String(v.width === undefined ? '' : v.width).trim() || '130', 'Grid width', { integer: true, min: 100, max: 220 });
    const b = {};
    for (const [k, n] of BLOCKS) b[k] = points(v[k], n);
    const filled = BLOCKS.filter(([k]) => b[k].length);
    if (!filled.length) L.fail('Fill at least one block to make a canvas.');
    return { name, b, width, filled, empty: BLOCKS.filter(([k]) => !b[k].length) };
  }

  const spec = {
    inputs: [
      { id: 'name', label: 'Business or idea', type: 'text', value: 'Saaf Wash: doorstep car washing, Karachi', wide: true },
      { id: 'segments', label: '1. Customer Segments', type: 'textarea', rows: 3, value: 'Office workers in DHA and Clifton with no time on weekdays\nFamilies with two or more cars', help: 'One point per line. Blocks are numbered in the order most people fill them.' },
      { id: 'value', label: '2. Value Propositions', type: 'textarea', rows: 3, value: 'Car washed at home or office, no queue\nWaterless spray: saves water\nFixed price shown before booking' },
      { id: 'channels', label: '3. Channels', type: 'textarea', rows: 3, value: 'WhatsApp booking\nFlyers in office buildings\nInstagram page' },
      { id: 'relationships', label: '4. Customer Relationships', type: 'textarea', rows: 3, value: 'Same washer each visit\nMonthly plan with reminders' },
      { id: 'revenue', label: '5. Revenue Streams', type: 'textarea', rows: 3, value: 'Single wash Rs 1,200\nMonthly plan (4 washes) Rs 4,000\nInterior cleaning add-on' },
      { id: 'resources', label: '6. Key Resources', type: 'textarea', rows: 3, value: '3 trained washers on motorbikes\nWaterless wash supplies' },
      { id: 'activities', label: '7. Key Activities', type: 'textarea', rows: 3, value: 'Route planning for each day\nQuality checks with photos' },
      { id: 'partners', label: '8. Key Partners', type: 'textarea', rows: 3, value: 'Building security and parking staff\nCleaning supply wholesaler' },
      { id: 'costs', label: '9. Cost Structure', type: 'textarea', rows: 3, value: 'Washer wages and fuel\nSupplies\nAdverts and flyers' },
      { id: 'layout', label: 'Layout', type: 'select', value: 'grid', options: Object.keys(LAYOUTS).map(k => ({ value: k, label: LAYOUTS[k] })) },
      { id: 'width', label: 'Grid width, at most (characters, 100 to 220)', type: 'number', value: '130', help: 'About 130 fits landscape A4 at the browser\'s small print size.' }
    ],
    compute(v) {
      const c = build(v);
      const head = [`BUSINESS MODEL CANVAS: ${c.name}`, ''];
      const body = v.layout === 'grid' ? grid(c.b, c.width)
        : [].concat(...BLOCKS.map(([k]) => cell(k, c.b[k], 80).concat(['']))).slice(0, -1);
      const next = c.empty[0];
      const items = [
        { label: 'Blocks filled', value: `${c.filled.length} of 9` },
        { label: 'Points written', value: String(L.sum(BLOCKS.map(([k]) => c.b[k].length))) },
        { label: 'Empty blocks', value: c.empty.length ? c.empty.map(e => e[1]).join(', ') : 'none: the canvas is complete' },
        { label: 'Next to fill', value: next ? `${next[1]}: ${next[2]}` : 'Check that each revenue stream matches a customer segment, and each cost a key activity or resource.' }
      ];
      return {
        items,
        table: { caption: 'Points by block', columns: ['#', 'Block', 'Point'], rows: [].concat(...BLOCKS.map(([k, n], i) => (c.b[k].length ? c.b[k].map(p => [i + 1, n, p]) : [[i + 1, n, '(empty)']]))) },
        text: head.concat(body).join('\n'), filename: 'business-model-canvas.txt',
        note: v.layout === 'grid' ? 'To print the grid, choose landscape in the print dialog; if lines wrap, lower the grid width.' : ''
      };
    }
  };
  return { meta, spec, wrap, grid, build, BLOCKS };
});
