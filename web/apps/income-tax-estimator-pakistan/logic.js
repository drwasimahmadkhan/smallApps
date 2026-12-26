(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'income-tax-estimator-pakistan',
    name: 'Income Tax Estimator (Pakistan)',
    tagline: 'Salaried income tax by slab for the current tax year',
    features: ['Annual and monthly tax from a monthly or yearly salary', 'Slab table you can edit when the budget changes', 'Surcharge on high incomes', 'Slab-by-slab breakdown and effective rate']
  };

  // Slabs for salaried individuals after the Finance Act 2026 (tax year 2027, July 2026 to
  // June 2027). Each row: income above this amount is taxed at this rate.
  const EXAMPLE_SLABS = [
    { over: '0', rate: '0' },
    { over: '600,000', rate: '1' },
    { over: '1,200,000', rate: '11' },
    { over: '2,200,000', rate: '20' },
    { over: '3,200,000', rate: '25' },
    { over: '4,100,000', rate: '29' },
    { over: '5,600,000', rate: '32' },
    { over: '7,000,000', rate: '35' }
  ];

  const blank = x => x === undefined || x === null || String(x).trim() === '';

  /** Turn the slab rows into sorted numbers; blank rows are skipped. */
  function readSlabs(rows) {
    const out = [];
    (rows || []).forEach((r, i) => {
      if (blank(r.over) && blank(r.rate)) return;
      const over = L.num(r.over, `Slab ${i + 1} "income above"`, { min: 0, max: 1e12 });
      const rate = L.num(r.rate, `Slab ${i + 1} rate`, { min: 0, max: 100 });
      out.push({ over, rate });
    });
    if (!out.length) L.fail('Add at least one tax slab.');
    for (let i = 1; i < out.length; i++) {
      if (out[i].over <= out[i - 1].over) L.fail(`Slab ${i + 1} must start above slab ${i} (list the slabs from lowest to highest).`);
    }
    if (out[0].over !== 0) out.unshift({ over: 0, rate: 0 }); // income below the first slab is tax-free
    return out;
  }

  /** Progressive tax: each slice of income is taxed at its own slab's rate. */
  function slabTax(income, slabs) {
    const parts = slabs.map((s, i) => {
      const upTo = i + 1 < slabs.length ? slabs[i + 1].over : Infinity;
      const inSlab = Math.max(0, Math.min(income, upTo) - s.over);
      return { over: s.over, upTo, rate: s.rate, inSlab, tax: inSlab * s.rate / 100 };
    });
    return { tax: L.sum(parts.map(p => p.tax)), parts };
  }

  function estimate(annualIncome, slabs, surchargePct, surchargeOver) {
    const { tax, parts } = slabTax(annualIncome, slabs);
    const surcharge = annualIncome > surchargeOver ? tax * surchargePct / 100 : 0;
    return { tax, surcharge, total: tax + surcharge, parts };
  }

  const spec = {
    inputs: [
      { id: 'salary', label: 'Taxable salary', type: 'number', value: '150,000', help: 'Salary that is taxable, after any exempt allowances.' },
      { id: 'period', label: 'Salary is', type: 'select', value: 'month', options: [{ value: 'month', label: 'Per month' }, { value: 'year', label: 'Per year' }] },
      { id: 'bonus', label: 'Bonus or other taxable pay this year', type: 'number', value: '0' },
      { id: 'surcharge', label: 'Surcharge on tax (%)', type: 'number', value: '0', help: 'None on salaries since July 2026. It was 9% above Rs 10 million in tax year 2026.' },
      { id: 'surchargeOver', label: 'Surcharge applies above (yearly income)', type: 'number', value: '10,000,000' },
      { id: 'slabs', label: 'Tax slabs (yearly)', type: 'rows', rowName: 'slab', wide: true,
        help: 'Slabs of tax year 2027 (July 2026 to June 2027). Check them on fbr.gov.pk and edit these rows when the budget changes.',
        columns: [{ id: 'over', label: 'Income above (Rs)', type: 'number' }, { id: 'rate', label: 'Rate on the part above (%)', type: 'number' }],
        value: EXAMPLE_SLABS }
    ],
    compute(v) {
      const amount = L.num(v.salary, 'Taxable salary', { min: 0, max: 1e11 });
      const period = L.choice({ month: 12, year: 1 }, v.period, 'salary period');
      const bonus = blank(v.bonus) ? 0 : L.num(v.bonus, 'Bonus', { min: 0, max: 1e11 });
      const sPct = blank(v.surcharge) ? 0 : L.num(v.surcharge, 'Surcharge', { min: 0, max: 100 });
      const sOver = blank(v.surchargeOver) ? 0 : L.num(v.surchargeOver, 'Surcharge threshold', { min: 0, max: 1e12 });
      const slabs = readSlabs(v.slabs);
      const income = amount * period + bonus;
      const r = estimate(income, slabs, sPct, sOver);
      const rs = n => 'Rs ' + L.fmt(n, 0);
      const items = [
        { label: 'Tax per month', value: rs(r.total / 12) },
        { label: 'Tax for the year', value: rs(r.total) },
        { label: 'Yearly taxable income', value: rs(income) },
        { label: 'Effective tax rate', value: income > 0 ? L.pct(r.total / income * 100) : '0.00%' },
        { label: 'Average take-home per month after this tax', value: rs((income - r.total) / 12) }
      ];
      if (r.surcharge > 0) items.splice(2, 0, { label: `Surcharge (${L.fmtSmart(sPct)}% of tax)`, value: rs(r.surcharge) });
      return {
        items,
        table: {
          caption: 'Tax by slab',
          columns: ['Slab', 'Rate', 'Income in slab', 'Tax'],
          rows: r.parts.map(p => [isFinite(p.upTo) ? `${L.fmt(p.over, 0)} to ${L.fmt(p.upTo, 0)}` : `Above ${L.fmt(p.over, 0)}`, L.fmtSmart(p.rate) + '%', L.fmt(p.inSlab, 0), L.fmt(p.tax, 0)])
        },
        note: 'An estimate for salaried individuals only. The slabs are those of tax year 2027 (July 2026 to June 2027) and can be edited; they are not official advice, so check FBR before filing. Tax credits (such as for donations or pension funds) are not included.'
      };
    }
  };
  return { meta, spec, readSlabs, slabTax, estimate, EXAMPLE_SLABS };
});
