(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'average-calculator', name: 'Average Calculator', tagline: 'Simple and weighted averages',
    features: ['Simple average (mean) or weighted average', 'Weights as percentages, credit hours, quantities or anything else', 'Each item\'s share of the weight and what it adds to the average', 'The value you need next to reach a target average'] };

  const blank = x => x === undefined || x === null || String(x).trim() === '';
  // Plain decimals only (no 1e5 forms); L.num then checks that commas group thousands or lakhs (1,25,000).
  const DEC = /^[+-]?[\d,]*(?:\.\d*)?$/;
  function num(value, label, opts) {
    const s = String(value === undefined || value === null ? '' : value).trim().replace(/%$/, '').trim();
    if (s === '') L.fail(`Enter a number for ${label}.`);
    if (!DEC.test(s) || !/\d/.test(s)) L.fail(`Enter a valid number for ${label} (like 85 or 2.5).`);
    const n = L.num(s, label, opts);
    return n === 0 ? 0 : n;
  }

  /** items: [{value, weight}] -> average; weighted uses sum(w x v) / sum(w). */
  function average(items, weighted) {
    if (!items.length) L.fail('Add at least one value.');
    const W = weighted ? items.reduce((a, i) => a + i.weight, 0) : items.length;
    if (!(W > 0)) L.fail('The weights add up to 0. Give at least one item a weight above 0.');
    const S = items.reduce((a, i) => a + (weighted ? i.weight : 1) * i.value, 0);
    return { avg: S / W, total: S, weight: W };
  }
  /** Value needed from one more item (weight w) to bring the average to `target`. */
  const needed = (r, target, w) => (target * (r.weight + w) - r.total) / w;

  const spec = {
    inputs: [
      { id: 'items', label: 'Values', type: 'rows', rowName: 'value', wide: true, columns: [
        { id: 'name', label: 'Item', placeholder: 'Quiz 1' }, { id: 'value', label: 'Value', type: 'number', placeholder: '80' },
        { id: 'weight', label: 'Weight (weighted only)', type: 'number', placeholder: '20' }],
        value: [{ name: 'Assignments', value: '80', weight: '20' }, { name: 'Midterm', value: '90', weight: '30' }, { name: 'Final', value: '70', weight: '50' }] },
      { id: 'kind', label: 'Average type', type: 'select', value: 'weighted', options: [{ value: 'simple', label: 'Simple (every value counts the same)' }, { value: 'weighted', label: 'Weighted (use the weights)' }] },
      { id: 'target', label: 'Target average (optional)', type: 'number', value: '' },
      { id: 'nextWeight', label: 'Weight of the next item (weighted only)', type: 'number', value: '' }
    ],
    compute(v) {
      const kind = String(v.kind || 'simple');
      if (kind !== 'simple' && kind !== 'weighted') L.fail('Choose a simple or weighted average.');
      const weighted = kind === 'weighted';
      const rows = (v.items || []).map((r, i) => Object.assign({ row: i + 1 }, r)).filter(r => !blank(r.value) || !blank(r.weight));
      if (rows.length > 1000) L.fail('Use at most 1,000 values.');
      const items = rows.map(r => ({
        name: blank(r.name) ? `Item ${r.row}` : String(r.name).trim(),
        value: num(r.value, `Row ${r.row} value`, { min: -1e12, max: 1e12 }),
        weight: weighted ? num(r.weight, `Row ${r.row} weight`, { min: 0, max: 1e9 }) : 1
      }));
      const r = average(items, weighted);
      const f = x => L.fmtSmart(L.round(x, 4), 4);
      const out = [
        { label: weighted ? 'Weighted average' : 'Average (mean)', value: f(r.avg) },
        { label: 'Number of values', value: String(items.length) },
        { label: weighted ? 'Total weight' : 'Sum of values', value: f(weighted ? r.weight : r.total) },
        { label: 'Lowest and highest value', value: `${f(Math.min.apply(null, items.map(i => i.value)))} and ${f(Math.max.apply(null, items.map(i => i.value)))}` }
      ];
      if (weighted) out.push({ label: 'Simple average, for comparison', value: f(items.reduce((a, i) => a + i.value, 0) / items.length) });
      if (!blank(v.target)) {
        const t = num(v.target, 'Target average', { min: -1e12, max: 1e12 });
        let w = 1;
        if (weighted) {
          if (blank(v.nextWeight)) L.fail('Enter the weight of the next item to work out what you need on it.');
          w = num(v.nextWeight, 'Weight of the next item', { positive: true, max: 1e9 });
        }
        out.push({ label: `Needed on the next item for an average of ${f(t)}`, value: f(needed(r, t, w)), highlight: true });
      }
      return {
        items: out,
        table: { columns: weighted ? ['Item', 'Value', 'Weight', 'Share of weight', 'Adds to average'] : ['Item', 'Value'],
          rows: items.map(i => weighted ? [i.name, f(i.value), f(i.weight), L.pct(i.weight / r.weight * 100, 1), f(i.weight * i.value / r.weight)] : [i.name, f(i.value)]) },
        note: weighted ? 'Weighted average = sum of (value × weight) ÷ sum of weights. Weights do not need to add up to 100.' : 'Average = sum of values ÷ number of values.'
      };
    }
  };
  return { meta, spec, average, needed };
});
