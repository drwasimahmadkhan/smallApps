(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'sales-tax-gst-calculator', name: 'Sales Tax / GST Calculator', tagline: 'Add or remove tax from a price at any rate',
    features: ['Add tax to a net price', 'Extract tax from a tax-inclusive price'] };
  function addTax(net, rate) { const tax = net * rate / 100; return { net, tax, gross: net + tax }; }
  function removeTax(gross, rate) { const net = gross / (1 + rate / 100); return { net, tax: gross - net, gross }; }
  const spec = {
    inputs: [
      { id: 'amount', label: 'Amount', type: 'number', value: '1,000' },
      { id: 'rate', label: 'Tax rate (%)', type: 'number', value: '18' },
      { id: 'mode', label: 'The amount is', type: 'select', value: 'net', options: [{ value: 'net', label: 'Before tax (add tax)' }, { value: 'gross', label: 'Including tax (remove tax)' }] }
    ],
    compute(v) {
      const a = L.num(v.amount, 'Amount', { min: 0 });
      const rate = L.num(v.rate, 'Tax rate', { min: 0, max: 1000 });
      const r = v.mode === 'gross' ? removeTax(a, rate) : addTax(a, rate);
      return { items: [{ label: v.mode === 'gross' ? 'Price before tax' : 'Price including tax', value: L.fmt(v.mode === 'gross' ? r.net : r.gross) }, { label: 'Tax amount', value: L.fmt(r.tax) }, { label: 'Net', value: L.fmt(r.net) }, { label: 'Gross', value: L.fmt(r.gross) }] };
    }
  };
  return { meta, spec, addTax, removeTax };
});
