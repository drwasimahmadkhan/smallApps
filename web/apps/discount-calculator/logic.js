(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'discount-calculator', name: 'Discount Calculator', tagline: 'Final price after one or more stacked discounts',
    features: ['Stack several discounts (e.g. 20% + 10%)', 'Shows the true combined discount', 'Optional flat coupon amount and sales tax'] };
  function apply(price, discounts, coupon) {
    let p = price;
    for (const d of discounts) p *= 1 - d / 100;
    p = Math.max(0, p - (coupon || 0));
    return { final: p, saved: price - p, effective: price ? (price - p) / price * 100 : 0 };
  }
  const spec = {
    inputs: [
      { id: 'price', label: 'Original price', type: 'number', value: '5,000' },
      { id: 'discounts', label: 'Discounts % (comma separated)', type: 'text', value: '20, 10', help: 'Each discount applies after the previous one.' },
      { id: 'coupon', label: 'Flat amount off after that (optional)', type: 'number', value: '' },
      { id: 'tax', label: 'Sales tax on the discounted price (%)', type: 'number', value: '0' }
    ],
    compute(v) {
      const opt = (x, label, o) => (x === undefined || x === null || String(x).trim() === '') ? 0 : L.num(x, label, o);
      const price = L.num(v.price, 'Price', { positive: true, max: 1e15 });
      const parts = String(v.discounts || '').split(',').map(s => s.replace('%', '').trim()).filter(Boolean);
      const coupon = opt(v.coupon, 'Flat amount off', { min: 0 });
      if (!parts.length && !coupon) L.fail('Enter at least one discount.');
      const ds = parts.map((s, i) => L.num(s, `Discount ${i + 1}`, { min: 0, max: 100 }));
      const tax = opt(v.tax, 'Sales tax', { min: 0, max: 100 });
      const r = apply(price, ds, coupon);
      const items = [{ label: 'Final price', value: L.fmt(r.final) }, { label: 'You save', value: L.fmt(r.saved) }, { label: 'Combined discount', value: L.pct(r.effective) }];
      if (tax > 0) items.push({ label: `Final price with ${L.fmtSmart(tax)}% tax`, value: L.fmt(r.final * (1 + tax / 100)) });
      return { items };
    }
  };
  return { meta, spec, apply };
});
