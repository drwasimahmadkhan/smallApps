(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'salary-breakdown-calculator',
    name: 'Salary Breakdown Calculator',
    tagline: 'Gross to net monthly pay with deductions and allowances',
    features: ['Basic pay plus any allowances, each marked taxable or tax-free', 'Deductions as a fixed amount, % of basic or % of gross',
      'Income tax from an editable slab table (example Pakistan salaried slabs included)', 'Monthly and yearly payslip breakdown with effective tax rate']
  };

  function isBlank(x) { return String(x === undefined || x === null ? '' : x).trim() === ''; }

  /**
   * Parse slab rows [{upTo, rate}] into ascending marginal slabs. The last
   * slab must have a blank "up to" (no upper limit).
   */
  function parseSlabs(rows) {
    const out = [];
    let prev = 0;
    (rows || []).forEach((r, i) => {
      if (isBlank(r.upTo) && isBlank(r.rate)) return;
      const rate = L.num(r.rate, `Slab ${i + 1} rate`, { min: 0, max: 100 });
      if (isBlank(r.upTo)) { out.push({ from: prev, upTo: Infinity, rate }); prev = Infinity; return; }
      if (prev === Infinity) L.fail('Only the last tax slab may have a blank "Up to".');
      const upTo = L.num(r.upTo, `Slab ${i + 1} "Up to"`, { min: 0, max: 1e13 });
      if (upTo <= prev) L.fail(`Slab ${i + 1}: "Up to" must be higher than the slab before it.`);
      out.push({ from: prev, upTo, rate });
      prev = upTo;
    });
    if (out.length && prev !== Infinity) L.fail('Leave "Up to" blank on the last tax slab so every income is covered.');
    return out;
  }

  /** Annual tax on an annual taxable income with marginal slabs. */
  function annualTax(income, slabs) {
    let tax = 0;
    for (const s of slabs) {
      if (income <= s.from) break;
      tax += (Math.min(income, s.upTo) - s.from) * s.rate / 100;
    }
    return tax;
  }

  function breakdown(basic, allowances, deductions, slabs) {
    const gross = basic + L.sum(allowances.map(a => a.amount));
    const taxableMonthly = basic + L.sum(allowances.filter(a => a.taxable).map(a => a.amount));
    const taxYear = slabs.length ? annualTax(taxableMonthly * 12, slabs) : 0;
    const taxMonth = taxYear / 12;
    const ded = deductions.map(d => ({ name: d.name, amount: d.kind === 'basic' ? basic * d.value / 100 : d.kind === 'gross' ? gross * d.value / 100 : d.value }));
    const totalDed = taxMonth + L.sum(ded.map(d => d.amount));
    return { gross, taxableMonthly, taxYear, taxMonth, ded, totalDed, net: gross - totalDed };
  }

  const KINDS = [{ value: 'fixed', label: 'Fixed amount' }, { value: 'basic', label: '% of basic' }, { value: 'gross', label: '% of gross' }];

  const spec = {
    inputs: [
      { id: 'basic', label: 'Basic salary per month (Rs)', type: 'number', value: '100,000' },
      { id: 'allowances', label: 'Allowances per month', type: 'rows', rowName: 'allowance', columns: [
        { id: 'name', label: 'Allowance', placeholder: 'House rent' },
        { id: 'amount', label: 'Amount (Rs)', type: 'number' },
        { id: 'taxable', label: 'Taxable?', type: 'select', value: 'yes', options: [{ value: 'yes', label: 'Taxable' }, { value: 'no', label: 'Tax-free' }] }],
        value: [{ name: 'House rent', amount: '45,000', taxable: 'yes' }, { name: 'Utilities', amount: '5,000', taxable: 'yes' }, { name: 'Medical', amount: '10,000', taxable: 'no' }] },
      { id: 'deductions', label: 'Deductions per month (besides income tax)', type: 'rows', rowName: 'deduction', columns: [
        { id: 'name', label: 'Deduction', placeholder: 'Provident fund' },
        { id: 'kind', label: 'Type', type: 'select', value: 'fixed', options: KINDS },
        { id: 'value', label: 'Amount or %', type: 'number' }],
        value: [{ name: 'Provident fund', kind: 'basic', value: '10' }, { name: 'EOBI', kind: 'fixed', value: '370' }] },
      { id: 'tax', label: 'Deduct income tax using the slabs below', type: 'checkbox', value: true },
      { id: 'slabs', label: 'Yearly income tax slabs (marginal rate on the part of income in each slab)', type: 'rows', rowName: 'slab', columns: [
        { id: 'upTo', label: 'Yearly taxable income up to (Rs, blank = no limit)', type: 'number' },
        { id: 'rate', label: 'Rate (%)', type: 'number' }],
        value: [{ upTo: '600,000', rate: '0' }, { upTo: '1,200,000', rate: '1' }, { upTo: '2,200,000', rate: '11' }, { upTo: '3,200,000', rate: '20' }, { upTo: '4,100,000', rate: '25' }, { upTo: '5,600,000', rate: '29' }, { upTo: '7,000,000', rate: '32' }, { upTo: '', rate: '35' }],
        help: 'Pakistan salaried slabs of tax year 2027 (July 2026 to June 2027). Rates change every budget, so check and edit them.' }
    ],
    compute(v) {
      const basic = L.num(v.basic, 'Basic salary', { min: 0, max: 1e11 });
      const allowances = (v.allowances || []).filter(a => !isBlank(a.amount)).map((a, i) => ({
        name: String(a.name || '').trim() || `Allowance ${i + 1}`,
        amount: L.num(a.amount, `${String(a.name || '').trim() || 'Allowance ' + (i + 1)} amount`, { min: 0, max: 1e11 }),
        taxable: a.taxable !== 'no'
      }));
      const deductions = (v.deductions || []).filter(d => !isBlank(d.value)).map((d, i) => {
        const name = String(d.name || '').trim() || `Deduction ${i + 1}`;
        if (!['fixed', 'basic', 'gross'].includes(d.kind || 'fixed')) L.fail(`${name}: choose a deduction type.`);
        const kind = d.kind || 'fixed';
        return { name, kind, value: L.num(d.value, `${name} ${kind === 'fixed' ? 'amount' : 'percentage'}`, kind === 'fixed' ? { min: 0, max: 1e11 } : { min: 0, max: 100 }) };
      });
      const slabs = v.tax ? parseSlabs(v.slabs) : [];
      if (v.tax && !slabs.length) L.fail('Add at least one tax slab, or untick income tax.');
      const r = breakdown(basic, allowances, deductions, slabs);
      if (r.gross <= 0) L.fail('Enter a basic salary or an allowance greater than 0.');
      if (r.net < 0) L.fail('Deductions are larger than the gross pay. Check the amounts and percentages.');
      const rows = [['Basic salary', 'Earning', L.fmt(basic, 0), L.fmt(basic * 12, 0)]];
      allowances.forEach(a => rows.push([a.name + (a.taxable ? '' : ' (tax-free)'), 'Earning', L.fmt(a.amount, 0), L.fmt(a.amount * 12, 0)]));
      rows.push(['Gross pay', 'Total', L.fmt(r.gross, 0), L.fmt(r.gross * 12, 0)]);
      if (v.tax) rows.push(['Income tax', 'Deduction', L.fmt(r.taxMonth, 0), L.fmt(r.taxYear, 0)]);
      r.ded.forEach(d => rows.push([d.name, 'Deduction', L.fmt(d.amount, 0), L.fmt(d.amount * 12, 0)]));
      rows.push(['Net pay', 'Take-home', L.fmt(r.net, 0), L.fmt(r.net * 12, 0)]);
      return {
        items: [
          { label: 'Net take-home pay per month', value: 'Rs ' + L.fmt(r.net, 0), highlight: true },
          { label: 'Gross pay per month', value: 'Rs ' + L.fmt(r.gross, 0) },
          { label: 'Income tax per month', value: 'Rs ' + L.fmt(r.taxMonth, 0) + (v.tax ? ` (Rs ${L.fmt(r.taxYear, 0)} a year)` : ' (not deducted)') },
          { label: 'Other deductions per month', value: 'Rs ' + L.fmt(r.totalDed - r.taxMonth, 0) },
          { label: 'Yearly taxable income', value: 'Rs ' + L.fmt(r.taxableMonthly * 12, 0) },
          { label: 'Effective tax rate on gross', value: L.pct(r.taxMonth / r.gross * 100, 1) },
          { label: 'Net take-home per year', value: 'Rs ' + L.fmt(r.net * 12, 0) }
        ],
        bars: [{ label: 'Take-home', value: r.net, display: L.fmt(r.net, 0) }, { label: 'Income tax', value: r.taxMonth, display: L.fmt(r.taxMonth, 0) }, { label: 'Other deductions', value: r.totalDed - r.taxMonth, display: L.fmt(r.totalDed - r.taxMonth, 0) }],
        table: { caption: 'Payslip breakdown', columns: ['Item', 'Type', 'Per month', 'Per year'], rows },
        note: 'Tax is worked out on the yearly taxable income (basic plus taxable allowances, times 12) and spread evenly over 12 months. The slab table is an editable example, not official advice; exemptions, rebates and bonuses are not included.'
      };
    }
  };
  return { meta, spec, parseSlabs, annualTax, breakdown };
});
