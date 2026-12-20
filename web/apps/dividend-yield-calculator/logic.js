(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'dividend-yield-calculator', name: 'Dividend Yield Calculator', tagline: 'Yield and annual income from dividend holdings',
    features: ['Several holdings at once with a portfolio total', 'Dividend as an amount per share or as a % of face value (as PSX announces it)', 'Payments per year for quarterly or half-yearly payers', 'Yield on today\'s price and on what you paid', 'Income after withholding tax, per year and per month']
  };

  const NUM_RE = /^[-+]?(\d[\d,]*\.?\d*|\.\d+)$/;
  function dec(value, label, opts) {
    const s = String(value === undefined || value === null ? '' : value).trim();
    if (s !== '' && !NUM_RE.test(s)) L.fail(`Enter a valid number for ${label}.`);
    return L.num(s, label, opts);
  }

  /** Dividend per share from "5", "Rs 5" or "50%" (percent of face value). */
  function dividendPerShare(text, faceValue, label) {
    let s = String(text === undefined || text === null ? '' : text).trim().replace(/^(rs\.?|pkr)\s*/i, '');
    if (/%$/.test(s)) {
      const p = dec(s.slice(0, -1), label, { min: 0, max: 10000 });
      return p / 100 * faceValue;
    }
    return dec(s, label, { min: 0, max: 1e7 });
  }

  /** Per-holding and portfolio figures. holdings: [{name, shares, price, dps, perYear, cost}] */
  function analyse(holdings, taxPct) {
    const rows = holdings.map(h => {
      const value = h.shares * h.price;
      const annualDps = h.dps * h.perYear;
      const income = h.shares * annualDps;
      return { ...h, value, annualDps, income, yieldPct: annualDps / h.price * 100, yocPct: h.cost ? annualDps / h.cost * 100 : null };
    });
    const value = L.sum(rows.map(r => r.value));
    const gross = L.sum(rows.map(r => r.income));
    const tax = gross * taxPct / 100;
    const costTotal = rows.every(r => r.cost) ? L.sum(rows.map(r => r.cost * r.shares)) : null;
    return { rows, value, gross, tax, net: gross - tax, yieldPct: gross / value * 100, netYieldPct: (gross - tax) / value * 100, costTotal };
  }

  const spec = {
    inputs: [
      { id: 'holdings', label: 'Holdings', type: 'rows', rowName: 'holding', columns: [
        { id: 'name', label: 'Stock', placeholder: 'OGDC' },
        { id: 'shares', label: 'Shares', type: 'number' },
        { id: 'price', label: 'Price now', type: 'number' },
        { id: 'dps', label: 'Dividend per payment (Rs or % of face value)', placeholder: '5 or 50%' },
        { id: 'perYear', label: 'Payments a year', type: 'select', value: '1', options: ['1', '2', '3', '4', '12'] },
        { id: 'cost', label: 'Cost per share (optional)', type: 'number' }],
        value: [
          { name: 'OGDC', shares: '100', price: '200', dps: '50%', perYear: '4', cost: '' },
          { name: 'HBL', shares: '50', price: '250', dps: '4.5', perYear: '4', cost: '' }] },
      { id: 'face', label: 'Face value per share (for % dividends)', type: 'number', value: '10', help: 'Most PSX shares have a face value of Rs 10.' },
      { id: 'tax', label: 'Withholding tax on dividends (%)', type: 'number', value: '15', help: 'Example rate only. The rate depends on the company and whether you are a filer; check the current Finance Act.' }
    ],
    compute(v) {
      const face = dec(v.face, 'Face value', { positive: true, max: 1e6 });
      const taxPct = dec(v.tax === '' ? '0' : v.tax, 'Withholding tax', { min: 0, max: 100 });
      const list = (v.holdings || []).filter(h => ['name', 'shares', 'price', 'dps', 'cost'].some(k => String(h[k] === undefined ? '' : h[k]).trim() !== ''));
      if (!list.length) L.fail('Add at least one holding with shares, price and dividend.');
      if (list.length > 500) L.fail('Enter at most 500 holdings.');
      const holdings = list.map((h, i) => {
        const name = String(h.name || '').trim() || `Holding ${i + 1}`;
        const per = String(h.perYear === undefined || h.perYear === '' ? '1' : h.perYear);
        if (!['1', '2', '3', '4', '12'].includes(per)) L.fail(`${name}: choose how many payments a year.`);
        const costText = String(h.cost === undefined ? '' : h.cost).trim();
        return {
          name,
          shares: dec(h.shares, `${name} shares`, { positive: true, max: 1e10 }),
          price: dec(h.price, `${name} price`, { positive: true, max: 1e7 }),
          dps: dividendPerShare(h.dps, face, `${name} dividend`),
          perYear: Number(per),
          cost: costText === '' ? null : dec(costText, `${name} cost per share`, { positive: true, max: 1e7 })
        };
      });
      const a = analyse(holdings, taxPct);
      const items = [
        { label: 'Portfolio yield (before tax)', value: L.pct(a.yieldPct) },
        { label: 'Annual dividend income', value: L.fmt(a.gross) },
        { label: `After ${L.fmtSmart(taxPct, 2)}% withholding tax`, value: `${L.fmt(a.net)} a year, ${L.fmt(a.net / 12)} a month` },
        { label: 'Yield after tax', value: L.pct(a.netYieldPct) },
        { label: 'Market value of holdings', value: L.fmt(a.value) }
      ];
      if (a.costTotal) items.push({ label: 'Yield on what you paid', value: L.pct(a.gross / a.costTotal * 100) });
      return {
        items,
        table: {
          caption: 'Per holding (dividend per share is for the whole year)',
          columns: ['Stock', 'Market value', 'Dividend/share/year', 'Yield', 'Yield on cost', 'Annual income', 'Share of income'],
          rows: a.rows.map(r => [r.name, L.fmt(r.value), L.fmt(r.annualDps), L.pct(r.yieldPct), r.yocPct === null ? '—' : L.pct(r.yocPct), L.fmt(r.income), a.gross > 0 ? L.pct(r.income / a.gross * 100, 1) : '—'])
        },
        bars: a.gross > 0 ? a.rows.map(r => ({ label: r.name, value: r.income, display: L.fmt(r.income, 0) })) : undefined,
        note: 'Yield uses the dividends you enter. Past dividends do not promise future ones; a cut lowers the yield.'
      };
    }
  };
  return { meta, spec, analyse, dividendPerShare };
});
