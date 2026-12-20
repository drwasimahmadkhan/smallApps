(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'swot-analysis-builder', name: 'SWOT Analysis Builder', tagline: 'Strengths, weaknesses, opportunities and threats',
    features: ['One point per line, with an optional importance from 1 to 5 ("Loyal customers | 5")', 'Each box sorted by importance, most important first',
      'Internal and external balance: strengths against weaknesses, opportunities against threats', 'Strategy ideas that pair your top points (the TOWS matrix: SO, WO, ST, WT)',
      'A tidy four-part report to print or copy'] };

  const BOXES = [['s', 'Strengths'], ['w', 'Weaknesses'], ['o', 'Opportunities'], ['t', 'Threats']];
  const ONE = { s: 'strength', w: 'weakness', o: 'opportunity', t: 'threat' };
  const DEFAULT_WEIGHT = 3;

  /** Lines "point | importance" (importance 1-5, blank = 3). Bullets and numbering are stripped. */
  function parseBox(text, name) {
    const out = [];
    String(text === undefined || text === null ? '' : text).split(/\r?\n/).forEach((raw, i) => {
      const line = raw.trim().replace(/^([-*•]|\d+[.)])\s*/, '');
      if (!line) return;
      const bar = line.lastIndexOf('|');
      let point = line, weight = DEFAULT_WEIGHT;
      if (bar !== -1) {
        point = line.slice(0, bar).trim();
        const w = line.slice(bar + 1).trim();
        if (w !== '') {
          if (!/^\d+$/.test(w)) L.fail(`${name}, line ${i + 1}: after | write an importance from 1 to 5, like "Loyal customers | 5".`);
          weight = L.num(w, `${name} line ${i + 1} importance`, { integer: true, min: 1, max: 5 });
        }
      }
      if (!point) L.fail(`${name}, line ${i + 1}: write the point before the |.`);
      if (point.length > 200) L.fail(`${name}, line ${i + 1}: keep each point under 200 characters.`);
      out.push({ point, weight, order: out.length });
    });
    if (out.length > 15) L.fail(`${name}: keep it to the 15 most important points.`);
    return out.sort((a, b) => b.weight - a.weight || a.order - b.order);
  }

  function analyse(v) {
    const subject = String(v.subject === undefined || v.subject === null ? '' : v.subject).trim();
    if (!subject) L.fail('Name the business, product or plan you are analysing.');
    if (subject.length > 100) L.fail('Keep the name under 100 characters.');
    const b = {};
    for (const [k, name] of BOXES) b[k] = parseBox(v[k], name);
    if (!BOXES.some(([k]) => b[k].length)) L.fail('Add at least one point in any of the four boxes.');
    const total = k => L.sum(b[k].map(x => x.weight));
    const internal = total('s') - total('w'), external = total('o') - total('t');
    const top = k => (b[k][0] ? b[k][0].point : null);
    const ideas = [
      ['SO (use strengths to seize opportunities)', 's', 'o', (s, o) => `Use "${s}" to make the most of "${o}".`],
      ['WO (fix weaknesses to seize opportunities)', 'w', 'o', (w, o) => `Fix "${w}" so you can take "${o}".`],
      ['ST (use strengths against threats)', 's', 't', (s, t) => `Use "${s}" to protect against "${t}".`],
      ['WT (shrink weaknesses that threats could hit)', 'w', 't', (w, t) => `Reduce "${w}" before "${t}" makes it worse.`]
    ].filter(([, x, y]) => top(x) && top(y)).map(([label, x, y, f]) => ({ label, text: f(top(x), top(y)) }));
    let position;
    if (internal >= 0 && external >= 0) position = 'Strong inside, good outlook: grow (SO strategies)';
    else if (internal < 0 && external >= 0) position = 'Good outlook but weak inside: fix weaknesses first (WO strategies)';
    else if (internal >= 0) position = 'Strong inside but risky outlook: defend with your strengths (ST strategies)';
    else position = 'Weak inside and risky outlook: cut risks and costs (WT strategies)';
    return { subject, b, internal, external, total, ideas, position };
  }

  const signed = n => (n > 0 ? '+' + n : String(n));

  const spec = {
    inputs: [
      { id: 'subject', label: 'What are you analysing?', type: 'text', value: 'Ghar ka Khana tiffin service', wide: true },
      { id: 's', label: 'Strengths (inside, helpful)', type: 'textarea', rows: 4, value: 'Loyal office customers | 5\nHome-style recipes | 4\nLow rent kitchen | 3', help: 'One per line; add | and 1 to 5 for importance (blank = 3).' },
      { id: 'w', label: 'Weaknesses (inside, harmful)', type: 'textarea', rows: 4, value: 'No online ordering | 4\nOne delivery rider | 4' },
      { id: 'o', label: 'Opportunities (outside, helpful)', type: 'textarea', rows: 4, value: 'Food delivery apps growing | 5\nNew offices opening on the main road | 3' },
      { id: 't', label: 'Threats (outside, harmful)', type: 'textarea', rows: 4, value: 'Rising flour and ghee prices | 4\nNew canteen in the business centre | 3' }
    ],
    compute(v) {
      const a = analyse(v);
      const rows = [];
      for (const [k, name] of BOXES) for (const x of a.b[k]) rows.push([name, x.point, x.weight]);
      const lines = [`SWOT ANALYSIS: ${a.subject}`, ''];
      for (const [k, name] of BOXES) {
        lines.push(`${name.toUpperCase()} (${a.b[k].length})`);
        lines.push(...(a.b[k].length ? a.b[k].map(x => `  - ${x.point} [${x.weight}/5]`) : ['  (none yet)']), '');
      }
      if (a.ideas.length) { lines.push('STRATEGY IDEAS'); a.ideas.forEach(i => lines.push(`  ${i.label.split(' ')[0]}: ${i.text}`)); }
      return {
        items: [
          { label: 'Overall position', value: a.position },
          { label: 'Internal balance (strengths − weaknesses)', value: `${signed(a.internal)} (${a.total('s')} − ${a.total('w')})` },
          { label: 'External balance (opportunities − threats)', value: `${signed(a.external)} (${a.total('o')} − ${a.total('t')})` },
          { label: 'Points', value: BOXES.map(([k, n]) => `${a.b[k].length} ${a.b[k].length === 1 ? ONE[k] : n.toLowerCase()}`).join(', ') }
        ].concat(a.ideas.map(i => ({ label: i.label, value: i.text }))),
        table: { caption: 'All points, most important first in each box', columns: ['Box', 'Point', 'Importance (1-5)'], rows },
        text: lines.join('\n').trim(), filename: 'swot-analysis.txt',
        note: 'The balances add up your importance marks, so they are a rough guide to talk through, not a verdict. Strengths and weaknesses are inside your control; opportunities and threats come from outside.'
      };
    }
  };
  return { meta, spec, parseBox, analyse };
});
