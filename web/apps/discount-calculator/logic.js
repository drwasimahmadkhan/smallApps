(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'discount-calculator', name: 'Discount Calculator', tagline: 'Final price after one or more stacked discounts',
    features: ['Stack several discounts (e.g. 20% + 10%)', 'Shows the true combined discount', 'Optional flat coupon amount and sales tax'] };
  function apply(price, discounts, coupon) {
    let p = price;
    const steps = [];
    for (const d of discounts) { p *= 1 - d / 100; steps.push([d, p]); }
    p = Math.max(0, p - (coupon || 0));
    return { final: p, saved: price - p, effective: price ? (price - p) / price * 100 : 0, steps };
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
      // "20, 10", "20% + 10%" or "20 10": each number is one discount.
      const parts = String(v.discounts || '').split(/[,;+\s]+/).map(s => s.replace(/%$/, '').trim()).filter(Boolean);
      if (parts.length > 10) L.fail('Enter at most 10 discounts.');
      const coupon = opt(v.coupon, 'Flat amount off', { min: 0, max: 1e15 });
      if (!parts.length && !coupon) L.fail('Enter at least one discount.');
      const ds = parts.map((s, i) => L.num(s, `Discount ${i + 1}`, { min: 0, max: 100 }));
      const tax = opt(v.tax, 'Sales tax', { min: 0, max: 100 });
      const r = apply(price, ds, coupon);
      const items = [{ label: 'Final price', value: L.fmt(r.final) }, { label: 'You save', value: L.fmt(r.saved) }, { label: 'Combined discount', value: L.pct(r.effective) }];
      if (tax > 0) items.push({ label: `Final price with ${L.fmtSmart(tax)}% tax`, value: L.fmt(r.final * (1 + tax / 100)) });
      const rows = [['Original price', '', L.fmt(price)]].concat(r.steps.map(([d, p], i) => [`Discount ${i + 1}`, L.fmtSmart(d, 2) + '% off', L.fmt(p)]));
      if (coupon) rows.push(['Flat amount off', '− ' + L.fmt(coupon), L.fmt(r.final)]);
      if (tax > 0) rows.push(['Sales tax', '+ ' + L.fmtSmart(tax, 2) + '%', L.fmt(r.final * (1 + tax / 100))]);
      return { items, table: { caption: 'Step by step', columns: ['Step', 'Change', 'Price after'], rows },
        note: 'Stacked discounts multiply, they do not add: 20% then 10% off is 28% off in total, not 30%.' };
    }
  };
  return { meta, spec, apply };
});
