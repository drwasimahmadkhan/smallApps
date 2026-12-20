(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'sales-tax-gst-calculator', name: 'Sales Tax / GST Calculator', tagline: 'Add or remove tax from a price at any rate',
    features: ['Add tax to a net price', 'Extract tax from a tax-inclusive price', 'Rounds tax to the paisa like an invoice', 'Compares the same amount at other rates'] };
  function addTax(net, rate) { const tax = net * rate / 100; return { net, tax, gross: net + tax }; }
  function removeTax(gross, rate) { const net = gross / (1 + rate / 100); return { net, tax: gross - net, gross }; }
  // Invoice arithmetic in whole paisa: the tax is rounded once and net + tax always equals the total shown.
  function invoice(amount, rate, mode) {
    const c = Math.round(amount * 100);
    if (mode === 'gross') { const net = Math.round(c * 100 / (100 + rate)); return { net: net / 100, tax: (c - net) / 100, gross: c / 100 }; }
    const tax = Math.round(c * rate / 100);
    return { net: c / 100, tax: tax / 100, gross: (c + tax) / 100 };
  }
  const OTHER_RATES = [5, 13, 15, 16, 17, 18, 25];
  const MODES = { net: 'Before tax (add tax)', gross: 'Including tax (remove tax)' };
  const spec = {
    inputs: [
      { id: 'amount', label: 'Amount (Rs)', type: 'number', value: '1,000' },
      { id: 'rate', label: 'Tax rate (%) — 18 is an example, check the rate that applies', type: 'number', value: '18' },
      { id: 'mode', label: 'The amount is', type: 'select', value: 'net', options: Object.keys(MODES).map((k) => ({ value: k, label: MODES[k] })) }
    ],
    compute(v) {
      const a = L.num(v.amount, 'Amount', { min: 0, max: 1e12 });
      const rate = L.num(v.rate, 'Tax rate', { min: 0, max: 1000 });
      const mode = v.mode === undefined || v.mode === '' ? 'net' : v.mode;
      L.choice(MODES, mode, 'choice for whether the amount includes tax');
      const r = invoice(a, rate, mode);
      const items = [{ label: mode === 'gross' ? 'Price before tax' : 'Price including tax', value: L.fmt(mode === 'gross' ? r.net : r.gross), highlight: true },
        { label: 'Tax amount', value: L.fmt(r.tax) }, { label: 'Before tax (net)', value: L.fmt(r.net) }, { label: 'Including tax (gross)', value: L.fmt(r.gross) },
        { label: 'Tax as a share of the final price', value: r.gross > 0 ? L.pct(r.tax / r.gross * 100) : L.pct(rate / (100 + rate) * 100) }];
      const rates = OTHER_RATES.indexOf(rate) >= 0 ? OTHER_RATES : OTHER_RATES.concat([rate]).sort((x, y) => x - y);
      const rows = rates.map((k) => { const o = invoice(a, k, mode); return [L.fmt(k, k % 1 ? 2 : 0) + '%' + (k === rate ? ' (yours)' : ''), L.fmt(o.tax), L.fmt(o.net), L.fmt(o.gross)]; });
      return { items,
        table: { caption: 'The same amount at other rates (examples only; rates differ by goods, service and province)', columns: ['Rate', 'Tax', 'Before tax', 'Including tax'], rows },
        note: 'Worked in whole paisa: the tax is rounded once to the nearest paisa, so before-tax plus tax always equals the total.' +
          (mode === 'gross' ? ' Tax is taken out by dividing by (1 + rate), not by cutting the rate off the total.' : '') };
    }
  };
  return { meta, spec, addTax, removeTax, invoice };
});
