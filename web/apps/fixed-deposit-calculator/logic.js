(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'fixed-deposit-calculator',
    name: 'Fixed Deposit Calculator',
    tagline: 'Maturity amount for a term deposit with payout options',
    features: ['Profit reinvested (compounded), paid out regularly, or paid at maturity', 'Monthly, quarterly, half-yearly or yearly profit',
      'Withholding tax on profit deducted at each credit', 'Full profit schedule and effective yearly yield']
  };

  const FREQ = { monthly: 1, quarterly: 3, half: 6, yearly: 12 };
  const FREQ_NAME = { monthly: 'monthly', quarterly: 'quarterly', half: 'half-yearly', yearly: 'yearly' };

  /**
   * Profit schedule. mode: 'compound' (profit added to the deposit each
   * period), 'payout' (profit paid to you each period) or 'maturity' (simple
   * profit paid at the end). Tax is withheld on every profit credit. A term
   * that is not a whole number of periods earns simple profit for the last
   * part-period, as banks do.
   */
  function deposit(principal, ratePct, months, mode, freq, taxPct, days) {
    const rate = ratePct / 100, tax = taxPct / 100;
    const rows = [];
    let bal = principal, gross = 0, taxTotal = 0, paidOut = 0;
    const credit = (label, profit) => {
      const t = profit * tax;
      gross += profit; taxTotal += t;
      if (mode === 'compound') bal += profit - t; else paidOut += profit - t;
      rows.push({ label, profit, tax: t, net: profit - t, balance: bal });
    };
    if (mode === 'maturity') {
      const years = days ? days / 365 : months / 12;
      credit(days ? `Day ${days}` : `Month ${months}`, principal * rate * years);
    } else {
      const f = FREQ[freq];
      const full = Math.floor(months / f), rest = months - full * f;
      for (let k = 1; k <= full; k++) credit(`Month ${k * f}`, bal * rate * f / 12);
      if (rest) credit(`Month ${months}`, bal * rate * rest / 12);
    }
    const maturity = mode === 'compound' ? bal : principal + (mode === 'maturity' ? paidOut : 0);
    const years = days ? days / 365 : months / 12;
    const totalBack = principal + gross - taxTotal;
    return { rows, gross, taxTotal, net: gross - taxTotal, maturity, paidOut: mode === 'payout' ? paidOut : 0, totalBack,
      // Paid-out profit is not reinvested, so its yearly yield is simple.
      yieldPct: mode === 'payout' ? (gross - taxTotal) / principal / years * 100 : (Math.pow(totalBack / principal, 1 / years) - 1) * 100 };
  }

  const spec = {
    inputs: [
      { id: 'principal', label: 'Deposit amount (Rs)', type: 'number', value: '1,000,000' },
      { id: 'rate', label: 'Profit rate (% per year)', type: 'number', value: '11', help: 'Example figure. Use the rate your bank offers.' },
      { id: 'term', label: 'Term', type: 'number', value: '1' },
      { id: 'unit', label: 'Term unit', type: 'select', value: 'years', options: [{ value: 'years', label: 'Years' }, { value: 'months', label: 'Months' }, { value: 'days', label: 'Days (profit at maturity only)' }] },
      { id: 'mode', label: 'What happens to the profit', type: 'select', value: 'payout', options: [
        { value: 'payout', label: 'Paid out to me regularly' }, { value: 'compound', label: 'Reinvested (compounded)' }, { value: 'maturity', label: 'Paid with the deposit at maturity (simple)' }] },
      { id: 'freq', label: 'Profit paid or added', type: 'select', value: 'monthly', options: [
        { value: 'monthly', label: 'Monthly' }, { value: 'quarterly', label: 'Quarterly' }, { value: 'half', label: 'Half-yearly' }, { value: 'yearly', label: 'Yearly' }] },
      { id: 'tax', label: 'Withholding tax on profit (%)', type: 'number', value: '15', help: 'Example figure. In Pakistan the rate differs for filers and non-filers and changes with the budget, so check the current rate.' }
    ],
    compute(v) {
      const P = L.num(v.principal, 'Deposit amount', { positive: true, max: 1e13 });
      const rate = L.num(v.rate, 'Profit rate', { min: 0, max: 100 });
      const tax = L.num(v.tax === '' ? '0' : v.tax, 'Withholding tax', { min: 0, max: 100 });
      if (!['payout', 'compound', 'maturity'].includes(v.mode)) L.fail('Choose what happens to the profit.');
      if (!FREQ[v.freq]) L.fail('Choose how often profit is paid or added.');
      let months = 0, days = 0;
      if (v.unit === 'days') {
        days = L.num(v.term, 'Term in days', { integer: true, min: 1, max: 3650 });
        if (v.mode !== 'maturity') L.fail('For a term in days choose "Paid with the deposit at maturity".');
      } else if (v.unit === 'months' || v.unit === 'years') {
        const t = L.num(v.term, 'Term', { positive: true, max: v.unit === 'years' ? 50 : 600 });
        months = v.unit === 'years' ? t * 12 : t;
        if (!Number.isInteger(Math.round(months * 1e9) / 1e9)) L.fail('The term must be a whole number of months.');
        months = Math.round(months);
      } else L.fail('Choose a term unit.');
      const r = deposit(P, rate, months, v.mode, v.freq, tax, days);
      const items = [
        { label: v.mode === 'payout' ? 'Deposit returned at maturity' : 'Maturity amount (after tax)', value: 'Rs ' + L.fmt(r.maturity), highlight: true },
        { label: 'Total profit before tax', value: 'Rs ' + L.fmt(r.gross) },
        { label: 'Tax withheld', value: 'Rs ' + L.fmt(r.taxTotal) },
        { label: 'Profit after tax', value: 'Rs ' + L.fmt(r.net) }
      ];
      if (v.mode === 'payout') items.splice(1, 0, { label: `Profit paid ${FREQ_NAME[v.freq]} (after tax)`, value: 'Rs ' + L.fmt(r.rows[0].net) + (r.rows.length > 1 && Math.abs(r.rows[r.rows.length - 1].net - r.rows[0].net) > 0.005 ? ` (last payment Rs ${L.fmt(r.rows[r.rows.length - 1].net)})` : '') });
      items.push({ label: 'Effective yearly yield after tax', value: L.pct(r.yieldPct, 2) + (v.mode === 'payout' ? ' (simple, payouts not reinvested)' : '') });
      items.push({ label: 'Total you get back', value: 'Rs ' + L.fmt(r.totalBack) });
      return {
        items,
        table: { caption: 'Profit schedule', columns: ['When', 'Profit', 'Tax', 'Net profit', v.mode === 'compound' ? 'Balance' : 'Deposit'],
          rows: r.rows.map(x => [x.label, L.fmt(x.profit), L.fmt(x.tax), L.fmt(x.net), L.fmt(x.balance)]) },
        note: 'Profit for each period is the yearly rate × months ÷ 12 (or × days ÷ 365). Banks may count days exactly and round each credit, so their figures can differ by a few rupees. Early withdrawal usually earns a lower rate.'
      };
    }
  };
  return { meta, spec, deposit };
});
