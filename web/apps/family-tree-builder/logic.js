(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'family-tree-builder', name: 'Family Tree Builder', tagline: 'Simple family tree chart',
    features: ['Add each person with their parent, birth year and spouse', 'Draws the descendants of each eldest ancestor as a text tree, or as an SVG chart to download and print',
      'Children listed eldest first', 'Counts people, generations and the largest family', 'Catches mistakes: a parent not in the list, the same name twice, someone listed as their own ancestor, a child born before the parent'] };

  const OUTPUTS = { text: 'Text tree (copy or download)', svg: 'Chart picture (SVG to download and print)' };
  const MAX_PEOPLE = 300;
  const BOX_W = 160, BOX_H = 46, GAP_X = 20, GAP_Y = 50, PAD = 20;
  const clean = x => String(x === undefined || x === null ? '' : x).trim().replace(/\s+/g, ' ');
  const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

  /** Reads and checks the rows; returns the people and each one's children, eldest first. */
  function parse(rows) {
    const list = (Array.isArray(rows) ? rows : []).map((r, i) => ({ line: i + 1, name: clean(r && r.name), parent: clean(r && r.parent), born: clean(r && r.born), spouse: clean(r && r.spouse) }))
      .filter(p => p.name || p.parent || p.born || p.spouse);
    if (!list.length) L.fail('Add at least one person.');
    if (list.length > MAX_PEOPLE) L.fail(`A tree can have at most ${MAX_PEOPLE} people.`);
    const byKey = new Map();
    for (const p of list) {
      if (!p.name) L.fail(`Row ${p.line}: enter the person's name.`);
      if (p.name.length > 60 || p.spouse.length > 60) L.fail(`Row ${p.line}: keep names under 60 characters.`);
      const key = p.name.toLowerCase();
      if (byKey.has(key)) L.fail(`"${p.name}" appears twice. Make each name unique, for example "Ali Khan (Lahore)".`);
      byKey.set(key, p);
      p.year = p.born ? L.num(p.born, `the birth year of ${p.name}`, { integer: true, min: 1000, max: 2100 }) : null;
      p.children = [];
    }
    for (const p of list) {
      if (!p.parent) continue;
      const par = byKey.get(p.parent.toLowerCase());
      if (!par) L.fail(`The parent "${p.parent}" of ${p.name} is not in the list. Add them as a person first (or leave the parent blank).`);
      if (par === p) L.fail(`${p.name} cannot be their own parent.`);
      if (par.year !== null && p.year !== null && p.year <= par.year) L.fail(`${p.name} (born ${p.year}) is listed as a child of ${par.name} (born ${par.year}). Check the years or the parent.`);
      p.parentP = par;
      par.children.push(p);
    }
    for (const p of list) {
      const seen = new Set([p]);
      for (let a = p.parentP; a; a = a.parentP) {
        if (seen.has(a)) L.fail(`The parents form a loop around ${p.name}: someone is listed as their own ancestor.`);
        seen.add(a);
      }
    }
    const order = (a, b) => (a.year === null ? 1e9 : a.year) - (b.year === null ? 1e9 : b.year) || a.line - b.line;
    for (const p of list) p.children.sort(order);
    const roots = list.filter(p => !p.parentP).sort(order);
    const gen = (p, g) => { p.gen = g; p.children.forEach(c => gen(c, g + 1)); };
    roots.forEach(r => gen(r, 1));
    return { list, roots };
  }

  const label = p => p.name + (p.year !== null ? ` (b. ${p.year})` : '') + (p.spouse ? ` + ${p.spouse}` : '');

  function textTree(roots) {
    const out = [];
    const walk = (p, prefix, last, top) => {
      out.push(top ? label(p) : prefix + (last ? '└── ' : '├── ') + label(p));
      const next = top ? '' : prefix + (last ? '    ' : '│   ');
      p.children.forEach((c, i) => walk(c, next, i === p.children.length - 1, false));
    };
    roots.forEach((r, i) => { if (i) out.push(''); walk(r, '', true, true); });
    return out.join('\n') + '\n';
  }

  /** Simple tidy layout: each person with no children takes the next column; a parent sits centred over its children. */
  function svgChart(roots, maxGen) {
    let slot = 0;
    const place = p => {
      if (!p.children.length) p.x = slot++;
      else { p.children.forEach(place); p.x = (p.children[0].x + p.children[p.children.length - 1].x) / 2; }
    };
    roots.forEach(r => { place(r); slot += 0.5; });
    const W = Math.ceil(PAD * 2 + (slot - 0.5) * (BOX_W + GAP_X) - GAP_X), H = PAD * 2 + maxGen * (BOX_H + GAP_Y) - GAP_Y;
    const px = p => PAD + p.x * (BOX_W + GAP_X), py = p => PAD + (p.gen - 1) * (BOX_H + GAP_Y);
    const cut = (s, n) => ([...s].length > n ? [...s].slice(0, n - 1).join('') + '…' : s);
    const boxes = [], lines = [];
    const walk = p => {
      const x = px(p), y = py(p);
      boxes.push(`<g><rect x="${x}" y="${y}" width="${BOX_W}" height="${BOX_H}" rx="6" fill="#f0fdfa" stroke="#0f766e"/>`
        + `<text x="${x + BOX_W / 2}" y="${y + 19}" text-anchor="middle" font-size="13" font-weight="700">${esc(cut(p.name, 22))}</text>`
        + `<text x="${x + BOX_W / 2}" y="${y + 36}" text-anchor="middle" font-size="11" fill="#444">${esc(cut([p.year !== null ? 'b. ' + p.year : '', p.spouse ? '+ ' + p.spouse : ''].filter(Boolean).join('  '), 26))}</text></g>`);
      if (p.children.length) {
        const midY = y + BOX_H + GAP_Y / 2;
        lines.push(`<path d="M${x + BOX_W / 2} ${y + BOX_H}V${midY}"/>`);
        const xs = p.children.map(c => px(c) + BOX_W / 2);
        if (xs.length > 1) lines.push(`<path d="M${Math.min(...xs)} ${midY}H${Math.max(...xs)}"/>`);
        xs.forEach(cx => lines.push(`<path d="M${cx} ${midY}V${midY + GAP_Y / 2}"/>`));
      }
      p.children.forEach(walk);
    };
    roots.forEach(walk);
    return `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" font-family="Arial, sans-serif">\n<rect width="${W}" height="${H}" fill="#ffffff"/>\n<g fill="none" stroke="#0f766e" stroke-width="1.5">\n${lines.join('\n')}\n</g>\n${boxes.join('\n')}\n</svg>\n`;
  }

  const spec = {
    inputs: [
      { id: 'people', label: 'People', type: 'rows', rowName: 'person', columns: [
        { id: 'name', label: 'Name', type: 'text' },
        { id: 'parent', label: 'Parent (name as written above)', type: 'text' },
        { id: 'born', label: 'Born (year)', type: 'number' },
        { id: 'spouse', label: 'Spouse', type: 'text' }],
      value: [
        { name: 'Muhammad Aslam', parent: '', born: '1938', spouse: 'Zubaida' },
        { name: 'Tariq Aslam', parent: 'Muhammad Aslam', born: '1962', spouse: 'Nasreen' },
        { name: 'Shazia', parent: 'Muhammad Aslam', born: '1966', spouse: 'Khalid' },
        { name: 'Bilal', parent: 'Tariq Aslam', born: '1990', spouse: 'Hira' },
        { name: 'Sana', parent: 'Tariq Aslam', born: '1993', spouse: '' },
        { name: 'Ayaan', parent: 'Bilal', born: '2018', spouse: '' },
        { name: 'Hamza', parent: 'Shazia', born: '1994', spouse: '' }] },
      { id: 'title', label: 'Chart title', type: 'text', value: 'Aslam family' },
      { id: 'output', label: 'Show as', type: 'select', value: 'text', options: Object.keys(OUTPUTS).map(k => ({ value: k, label: OUTPUTS[k] })) }
    ],
    compute(v) {
      L.choice(OUTPUTS, v.output, 'output');
      const title = clean(v.title);
      if (title.length > 80) L.fail('Keep the title under 80 characters.');
      const { list, roots } = parse(v.people);
      const gens = Math.max(...list.map(p => p.gen));
      const big = list.reduce((a, p) => (p.children.length > a.children.length ? p : a), list[0]);
      const tree = textTree(roots);
      let text, filename, mime;
      if (v.output === 'svg') {
        const svg = svgChart(roots, gens);
        text = title ? svg.replace('<rect width=', `<title>${esc(title)}</title>\n<rect width=`) : svg;
        filename = 'family-tree.svg'; mime = 'image/svg+xml';
      } else { text = (title ? title + '\n' + '='.repeat([...title].length) + '\n\n' : '') + tree; filename = 'family-tree.txt'; mime = 'text/plain'; }
      return {
        items: [
          { label: 'People', value: String(list.length) },
          { label: 'Generations', value: String(gens) },
          { label: roots.length === 1 ? 'Eldest ancestor' : 'Separate trees', value: roots.length === 1 ? roots[0].name : `${roots.length}: ${roots.map(r => r.name).join(', ')}` },
          { label: 'Largest family', value: big.children.length ? `${big.name}: ${big.children.length} child${big.children.length === 1 ? '' : 'ren'}` : 'No children added yet' }
        ],
        text, filename, mime,
        table: { caption: 'Everyone', columns: ['Name', 'Generation', 'Parent', 'Children', 'Born'], rows: list.slice().sort((a, b) => a.gen - b.gen || a.line - b.line).map(p => [p.name, p.gen, p.parentP ? p.parentP.name : '—', p.children.length, p.year === null ? '' : p.year]) },
        note: 'Each person is drawn under one parent (the one you name); spouses are shown beside them. To show both sides of a family, make a tree for each.'
      };
    }
  };
  return { meta, spec, parse, textTree };
});
