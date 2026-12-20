(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'pay-raise-calculator',
    name: 'Pay Raise Calculator',
    tagline: 'New salary and difference after a percentage raise',
    features: ['Raise as a percentage, a fixed amount, or work out the % from a new salary', 'Monthly and yearly figures',
      'Real raise after inflation and the salary needed just to keep up', 'Handles pay cuts too']
  };

  // L.num also reads 0x/0b forms; only plain decimal numbers are accepted here.
  function num(value, label, opts) {
    const s = String(value === undefined || value === null ? '' : value).trim().replace(/,/g, '');
    if (s !== '' && !/^[+-]?(\d+\.?\d*|\.\d+)(e[+-]?\d+)?$/i.test(s)) L.fail(`Enter a valid number for ${label}.`);
    return L.num(value, label, opts);
  }

  /** Raise from monthly salary `cur`; returns the new monthly salary and the %. */
  function raise(cur, mode, value) {
    let next;
    if (mode === 'percent') next = cur * (1 + value / 100);
    else if (mode === 'amount') next = cur + value;
    else next = value;
    return { next, diff: next - cur, pct: (next - cur) / cur * 100 };
  }

  /** Real change in buying power: (1 + raise) / (1 + inflation) - 1, in %. */
  function realRaise(pct, inflationPct) { return ((1 + pct / 100) / (1 + inflationPct / 100) - 1) * 100; }

  const spec = {
    inputs: [
      { id: 'salary', label: 'Current salary', type: 'number', value: '100,000' },
      { id: 'period', label: 'Salary is', type: 'select', value: 'month', options: [{ value: 'month', label: 'Per month' }, { value: 'year', label: 'Per year' }] },
      { id: 'mode', label: 'Raise given as', type: 'select', value: 'percent', options: [{ value: 'percent', label: 'Percentage (%)' }, { value: 'amount', label: 'Amount added (same period as salary)' }, { value: 'new', label: 'New salary (find the %)' }] },
      { id: 'value', label: 'Raise % / amount / new salary', type: 'number', value: '15' },
      { id: 'inflation', label: 'Inflation over the year (%, optional)', type: 'number', value: '10', help: 'Example figure; use the latest yearly inflation rate you trust.' }
    ],
    compute(v) {
      const salary = num(v.salary, 'Current salary', { positive: true, max: 1e12 });
      if (v.period !== 'month' && v.period !== 'year') L.fail('Choose whether the salary is per month or per year.');
      if (!['percent', 'amount', 'new'].includes(v.mode)) L.fail('Choose how the raise is given.');
      const label = v.mode === 'percent' ? 'Raise %' : v.mode === 'amount' ? 'Raise amount' : 'New salary';
      const value = num(v.value, label, v.mode === 'percent' ? { min: -90, max: 1000 } : v.mode === 'amount' ? { min: -0.9 * salary, max: 10 * salary } : { positive: true, max: 11 * salary });
      const m = v.period === 'year' ? 12 : 1;
      const cur = salary / m;
      const r = raise(cur, v.mode, v.mode === 'percent' ? value : value / m);
      const word = r.diff < 0 ? 'cut' : 'raise';
      const items = [
        { label: 'New monthly salary', value: L.fmt(r.next) },
        { label: 'New yearly salary', value: L.fmt(r.next * 12) },
        { label: `Monthly ${word}`, value: L.fmt(Math.abs(r.diff)) },
        { label: `Yearly ${word}`, value: L.fmt(Math.abs(r.diff) * 12) },
        { label: `${word === 'cut' ? 'Pay cut' : 'Raise'} %`, value: L.fmt(Math.abs(r.pct)) + '%' }
      ];
      let note = '';
      const inf = String(v.inflation === undefined ? '' : v.inflation).trim() === '' ? null : num(v.inflation, 'Inflation', { min: -50, max: 500 });
      if (inf !== null) {
        const real = realRaise(r.pct, inf);
        items.push({ label: 'Real raise after inflation', value: (real < 0 ? '−' : '') + L.fmt(Math.abs(real)) + '%' + (real < 0 ? ' (you can buy less than before)' : '') });
        items.push({ label: 'Monthly salary needed to keep up with inflation', value: L.fmt(cur * (1 + inf / 100)) });
        note = 'Real raise = (1 + raise) ÷ (1 + inflation) − 1. Income tax is not included; your take-home change may be smaller.';
      }
      return {
        items,
        table: { caption: 'Before and after', columns: ['Per', 'Current', 'New', 'Difference'], rows: [
          ['Month', L.fmt(cur), L.fmt(r.next), L.fmt(r.diff)],
          ['Year', L.fmt(cur * 12), L.fmt(r.next * 12), L.fmt(r.diff * 12)]
        ] },
        note
      };
    }
  };
  return { meta, spec, raise, realRaise };
});
