(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'payroll-calculator',
    name: 'Payroll Calculator',
    tagline: 'Gross, deductions and net for a team',
    features: ['Gross pay from basic, allowances and overtime', 'Provident fund, EOBI, income tax and other deductions', 'Net pay per person and for the whole team', 'Employer cost including employer contributions']
  };

  const blank = x => x === undefined || x === null || String(x).trim() === '';
  const opt = (x, label) => (blank(x) ? 0 : L.num(x, label, { min: 0, max: 1e10 }));

  /** One employee's month. Amounts are monthly. */
  function payslip(e, rules) {
    const overtime = e.otHours * e.otRate;
    const gross = e.basic + e.allowances + overtime;
    const pf = e.basic * rules.pfPct / 100;
    const eobi = rules.eobiEmployee;
    const deductions = pf + eobi + e.tax + e.other;
    return {
      name: e.name, basic: e.basic, allowances: e.allowances, overtime, gross, pf, eobi, tax: e.tax, other: e.other, deductions,
      net: gross - deductions,
      employerCost: gross + pf * rules.pfMatch / 100 + rules.eobiEmployer
    };
  }

  const spec = {
    inputs: [
      { id: 'team', label: 'Team', type: 'rows', rowName: 'person', wide: true,
        columns: [
          { id: 'name', label: 'Name' }, { id: 'basic', label: 'Basic', type: 'number' }, { id: 'allow', label: 'Allowances', type: 'number' },
          { id: 'ot', label: 'Overtime hours', type: 'number' }, { id: 'otRate', label: 'Rate per OT hour', type: 'number' },
          { id: 'tax', label: 'Income tax', type: 'number' }, { id: 'other', label: 'Other deductions', type: 'number' }],
        value: [
          { name: 'Ali', basic: '50,000', allow: '20,000', ot: '0', otRate: '0', tax: '1,000', other: '0' },
          { name: 'Sara', basic: '80,000', allow: '30,000', ot: '10', otRate: '600', tax: '3,500', other: '5,000' }
        ] },
      { id: 'pf', label: 'Provident fund (% of basic)', type: 'number', value: '10' },
      { id: 'pfMatch', label: 'Employer matches provident fund (%)', type: 'number', value: '100', help: '100 means the employer adds the same amount; 0 if there is no match.' },
      { id: 'eobiEmp', label: 'EOBI per person, employee share', type: 'number', value: '370', help: 'Example: 1% of a Rs 37,000 minimum wage. Check the current rate.' },
      { id: 'eobiEr', label: 'EOBI per person, employer share', type: 'number', value: '1,850', help: 'Example: 5% of a Rs 37,000 minimum wage.' }
    ],
    compute(v) {
      const rules = {
        pfPct: L.num(v.pf, 'Provident fund', { min: 0, max: 50 }),
        pfMatch: L.num(v.pfMatch, 'Employer match', { min: 0, max: 300 }),
        eobiEmployee: opt(v.eobiEmp, 'EOBI employee share'),
        eobiEmployer: opt(v.eobiEr, 'EOBI employer share')
      };
      const people = [];
      (v.team || []).forEach((row, i) => {
        const fields = ['name', 'basic', 'allow', 'ot', 'otRate', 'tax', 'other'];
        if (fields.every(f => blank(row[f]))) return;
        const n = `Row ${i + 1}`;
        const name = String(row.name || '').trim() || `Person ${i + 1}`;
        const slip = payslip({
          name,
          basic: L.num(row.basic, `${n} basic`, { min: 0, max: 1e10 }),
          allowances: opt(row.allow, `${n} allowances`),
          otHours: blank(row.ot) ? 0 : L.num(row.ot, `${n} overtime hours`, { min: 0, max: 744 }),
          otRate: opt(row.otRate, `${n} overtime rate`),
          tax: opt(row.tax, `${n} income tax`),
          other: opt(row.other, `${n} other deductions`)
        }, rules);
        if (slip.net < 0) L.fail(`${name}: deductions (${L.fmt(slip.deductions)}) are more than gross pay (${L.fmt(slip.gross)}).`);
        people.push(slip);
      });
      if (!people.length) L.fail('Add at least one person with a basic salary.');
      const tot = k => L.sum(people.map(p => p[k]));
      return {
        items: [
          { label: 'Total net pay (to bank)', value: L.fmt(tot('net')) },
          { label: 'Total gross pay', value: L.fmt(tot('gross')) },
          { label: 'Total deductions', value: L.fmt(tot('deductions')) },
          { label: 'Income tax to deposit', value: L.fmt(tot('tax')) },
          { label: 'Provident fund (employee + employer)', value: L.fmt(tot('pf') * (1 + rules.pfMatch / 100)) },
          { label: 'Total employer cost', value: L.fmt(tot('employerCost')) },
          { label: 'People', value: String(people.length) }
        ],
        table: {
          caption: 'Payroll sheet (monthly)',
          columns: ['Name', 'Gross', 'Provident fund', 'EOBI', 'Income tax', 'Other', 'Net pay', 'Employer cost'],
          rows: people.map(p => [p.name, L.fmt(p.gross), L.fmt(p.pf), L.fmt(p.eobi), L.fmt(p.tax), L.fmt(p.other), L.fmt(p.net), L.fmt(p.employerCost)])
            .concat([['Total', L.fmt(tot('gross')), L.fmt(tot('pf')), L.fmt(tot('eobi')), L.fmt(tot('tax')), L.fmt(tot('other')), L.fmt(tot('net')), L.fmt(tot('employerCost'))]])
        },
        note: 'Gross = basic + allowances + overtime. Net = gross − provident fund − EOBI − income tax − other deductions. Enter each person\'s monthly income tax (the Income Tax Estimator can work it out). EOBI amounts are editable examples.'
      };
    }
  };
  return { meta, spec, payslip };
});
