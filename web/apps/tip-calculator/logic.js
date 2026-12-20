(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'tip-calculator', name: 'Tip Calculator', tagline: 'Tip and per-person share with rounding options',
    features: ['Tip on the bill before or after tax', 'Split between any number of people', 'Round each share up to a whole amount'] };
  /** bill is before tax; the tip is worked on the bill before tax unless tipOnTax. */
  function tip(bill, pct, people, roundTo, taxPct, tipOnTax) {
    const tax = bill * (taxPct || 0) / 100;
    const t = (tipOnTax ? bill + tax : bill) * pct / 100, total = bill + tax + t;
    let each = total / people;
    if (roundTo > 0) each = Math.ceil(each / roundTo - 1e-9) * roundTo;
    return { tax, tip: t, total, each, paid: each * people, extra: each * people - total };
  }
  const TIP_ON = { before: 'Bill before tax', after: 'Bill after tax' };
  const ROUND = { '0': 'No rounding', '1': 'Nearest 1', '10': 'Nearest 10', '50': 'Nearest 50', '100': 'Nearest 100' };
  const spec = {
    inputs: [
      { id: 'bill', label: 'Bill amount', type: 'number', value: '4,850' },
      { id: 'pct', label: 'Tip (%)', type: 'number', value: '10' },
      { id: 'tax', label: 'Tax on the bill (%) (optional)', type: 'number', value: '0' },
      { id: 'tipOn', label: 'Work the tip out on', type: 'select', value: 'before', options: Object.keys(TIP_ON).map(k => ({ value: k, label: TIP_ON[k] })) },
      { id: 'people', label: 'Number of people', type: 'number', value: '3' },
      { id: 'round', label: 'Round each share up to', type: 'select', value: '10', options: ['0', '1', '10', '50', '100'].map(k => ({ value: k, label: ROUND[k] })) }
    ],
    compute(v) {
      const b = L.num(v.bill, 'Bill', { positive: true, max: 1e13 });
      const p = L.num(v.pct, 'Tip', { min: 0, max: 100 });
      const n = L.num(v.people, 'People', { integer: true, min: 1, max: 1000 });
      const tx = String(v.tax === undefined ? '' : v.tax).trim() === '' ? 0 : L.num(v.tax, 'Tax', { min: 0, max: 100 });
      L.choice(TIP_ON, String(v.tipOn), 'choice for what the tip is worked out on');
      L.choice(ROUND, String(v.round), 'rounding option');
      const r = tip(b, p, n, Number(v.round), tx, v.tipOn === 'after');
      const items = [{ label: n === 1 ? 'You pay' : 'Each person pays', value: L.fmt(r.each) }, { label: 'Tip', value: L.fmt(r.tip) }];
      if (r.tax > 0) items.push({ label: 'Tax', value: L.fmt(r.tax) });
      items.push({ label: 'Total with tip', value: L.fmt(r.total) });
      if (r.extra > 0.004) {
        items.push({ label: 'Extra from rounding (added to tip)', value: L.fmt(r.extra) });
        items.push({ label: n === 1 ? 'Paid in all' : `Paid in all (${n} × ${L.fmt(r.each)})`, value: L.fmt(r.paid) });
        items.push({ label: 'Tip actually left', value: `${L.fmt(r.tip + r.extra)} (${L.fmt((r.tip + r.extra) / b * 100, 1)}% of the bill)` });
      }
      return { items };
    }
  };
  return { meta, spec, tip };
});
