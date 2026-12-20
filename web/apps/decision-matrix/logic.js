(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'decision-matrix', name: 'Decision Matrix', tagline: 'Score options against weighted criteria',
    features: ['Any number of options and criteria', 'Weights of any size, shown as a share of the total', 'Weighted score out of 5 or 10 and as a percentage', 'Ranking with ties, the margin to the runner-up and a per-criterion breakdown'] };

  // Plain decimals only (L.num would also read 0x10 or drop stray commas).
  const DEC = /^[+-]?(?:\d{1,3}(?:,\d{3})+|\d+)?(?:\.\d*)?$/;
  function num(value, label, opts) {
    const s = String(value === undefined || value === null ? '' : value).trim();
    if (s === '') L.fail(`Enter a number for ${label}.`);
    if (!DEC.test(s) || !/\d/.test(s)) L.fail(`Enter a valid number for ${label} (like 7 or 7.5).`);
    const n = L.num(s, label, opts);
    return n === 0 ? 0 : n;
  }
  const blank = x => x === undefined || x === null || String(x).trim() === '';

  /**
   * options: names; criteria: [{name, weight, scores:[one per option]}].
   * Each option's result is the weighted average of its scores:
   * sum(weight x score) / sum(weights), so it stays on the score scale.
   */
  function evaluate(options, criteria) {
    const totalW = criteria.reduce((a, c) => a + c.weight, 0);
    if (!(totalW > 0)) L.fail('Give at least one criterion a weight above 0.');
    const results = options.map((name, i) => {
      const parts = criteria.map(c => c.weight * c.scores[i] / totalW);
      return { name, score: parts.reduce((a, b) => a + b, 0), parts };
    });
    const ranked = results.slice().sort((a, b) => b.score - a.score);
    let rank = 0;
    ranked.forEach((r, i) => { if (i === 0 || ranked[i - 1].score - r.score > 1e-9) rank = i + 1; r.rank = rank; });
    return { totalW, results, ranked };
  }

  const spec = {
    inputs: [
      { id: 'options', label: 'Options (comma separated)', type: 'text', value: 'Flat A, Flat B, Flat C', wide: true },
      { id: 'scale', label: 'Scores are out of', type: 'select', value: '10', options: [{ value: '10', label: '10' }, { value: '5', label: '5' }] },
      { id: 'criteria', label: 'Criteria', type: 'rows', rowName: 'criterion', wide: true, columns: [
        { id: 'name', label: 'Criterion', placeholder: 'Rent' },
        { id: 'weight', label: 'Weight (importance)', type: 'number', placeholder: '5' },
        { id: 'scores', label: 'Scores, one per option in order', placeholder: '8, 6, 7' }],
        value: [{ name: 'Rent', weight: '5', scores: '8, 6, 5' }, { name: 'Distance to work', weight: '3', scores: '5, 9, 6' }, { name: 'Size', weight: '2', scores: '7, 7, 9' }] }
    ],
    compute(v) {
      const options = String(v.options || '').split(/[,\n]/).map(s => s.trim()).filter(Boolean);
      if (options.length < 2) L.fail('List at least two options, separated by commas.');
      if (options.length > 20) L.fail('Use at most 20 options.');
      if (new Set(options.map(o => o.toLowerCase())).size !== options.length) L.fail('Each option needs a different name.');
      const scaleS = String(v.scale || '10');
      if (scaleS !== '10' && scaleS !== '5') L.fail('Choose whether scores are out of 5 or 10.');
      const max = Number(scaleS);
      const rows = (v.criteria || []).map((c, i) => Object.assign({ row: i + 1 }, c))
        .filter(c => !blank(c.name) || !blank(c.weight) || !blank(c.scores));
      if (!rows.length) L.fail('Add at least one criterion.');
      if (rows.length > 30) L.fail('Use at most 30 criteria.');
      const criteria = rows.map(c => {
        const name = blank(c.name) ? 'Criterion ' + c.row : String(c.name).trim();
        const weight = num(c.weight, `Row ${c.row} weight`, { min: 0, max: 1000 });
        const parts = String(c.scores === undefined ? '' : c.scores).split(',').map(s => s.trim());
        if (parts.length === 1 && parts[0] === '') L.fail(`Row ${c.row} (${name}): enter a score for each option.`);
        if (parts.length !== options.length) L.fail(`Row ${c.row} (${name}): enter ${options.length} scores, one per option, separated by commas (found ${parts.length}).`);
        const scores = parts.map((p, j) => num(p, `the ${name} score of ${options[j]}`, { min: 0, max }));
        return { name, weight, scores };
      });
      const r = evaluate(options, criteria);
      const top = r.ranked.filter(x => x.rank === 1);
      const next = r.ranked.find(x => x.rank > 1);
      const f = x => L.fmt(L.round(x, 2));
      const items = [
        { label: top.length > 1 ? 'Tied for best' : 'Best option', value: top.map(x => x.name).join(' and ') },
        { label: 'Weighted score', value: `${f(top[0].score)} / ${max} (${L.pct(top[0].score / max * 100, 1)})` },
        { label: 'Lead over the next option', value: next ? `${f(top[0].score - next.score)} points over ${next.name}` : 'All options tie' },
        { label: 'Total weight', value: L.fmtSmart(r.totalW, 4) }
      ];
      const text = criteria.map(c => `${c.name}: weight ${L.fmtSmart(c.weight, 4)} (${L.pct(c.weight / r.totalW * 100, 1)} of the total)\n` +
        options.map((o, i) => `  ${o}: score ${L.fmtSmart(c.scores[i], 4)} adds ${f(c.weight * c.scores[i] / r.totalW)}`).join('\n')).join('\n');
      return {
        items,
        table: { columns: ['Rank', 'Option', `Score / ${max}`, 'Percent'], rows: r.ranked.map(x => [x.rank, x.name, f(x.score), L.pct(x.score / max * 100, 1)]) },
        bars: r.ranked.map(x => ({ label: x.name, value: x.score, display: f(x.score) })),
        text,
        note: 'Each option\'s score is a weighted average: the sum of (weight × score) divided by the total weight. A small lead means the choice is close, so check the scores you were unsure about.'
      };
    }
  };
  return { meta, spec, evaluate };
});
