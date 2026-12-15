(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'tip-calculator', name: 'Tip Calculator', tagline: 'Tip and per-person share with rounding options',
    features: ['Tip on the bill before or after tax', 'Split between any number of people', 'Round each share up to a whole amount'] };
  function tip(bill, pct, people, roundTo) {
    const t = bill * pct / 100, total = bill + t;
    let each = total / people;
    if (roundTo > 0) each = Math.ceil(each / roundTo - 1e-9) * roundTo;
    return { tip: t, total, each, paid: each * people, extra: each * people - total };
  }
  const spec = {
    inputs: [
      { id: 'bill', label: 'Bill amount', type: 'number', value: '4,850' },
      { id: 'pct', label: 'Tip (%)', type: 'number', value: '10' },
      { id: 'people', label: 'Number of people', type: 'number', value: '3' },
      { id: 'round', label: 'Round each share up to', type: 'select', value: '10', options: [{ value: '0', label: 'No rounding' }, { value: '1', label: 'Nearest 1' }, { value: '10', label: 'Nearest 10' }, { value: '50', label: 'Nearest 50' }, { value: '100', label: 'Nearest 100' }] }
    ],
    compute(v) {
      const b = L.num(v.bill, 'Bill', { positive: true });
      const p = L.num(v.pct, 'Tip', { min: 0, max: 100 });
      const n = L.num(v.people, 'People', { integer: true, min: 1, max: 1000 });
      const r = tip(b, p, n, Number(v.round) || 0);
      const items = [{ label: 'Each person pays', value: L.fmt(r.each) }, { label: 'Tip', value: L.fmt(r.tip) }, { label: 'Total with tip', value: L.fmt(r.total) }];
      if (r.extra > 0.004) items.push({ label: 'Extra from rounding (added to tip)', value: L.fmt(r.extra) });
      return { items };
    }
  };
  return { meta, spec, tip };
});
