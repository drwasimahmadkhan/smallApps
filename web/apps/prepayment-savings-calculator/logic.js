(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'prepayment-savings-calculator',
    name: 'Prepayment Savings Calculator',
    tagline: 'Interest saved by prepaying a loan',
    features: ['Lump-sum prepayment now and/or extra every month', 'Choose a shorter loan or a smaller instalment',
      'Counts the bank\'s prepayment charge in the net saving', 'Before and after table: instalment, months, interest']
  };

  // L.num also reads 0x/0b forms; only plain decimal numbers are accepted here.
  function num(value, label, opts) {
    const s = String(value === undefined || value === null ? '' : value).trim().replace(/,/g, '');
    if (s !== '' && !/^[+-]?(\d+\.?\d*|\.\d+)(e[+-]?\d+)?$/i.test(s)) L.fail(`Enter a valid number for ${label}.`);
    return L.num(value, label, opts);
  }
  function optional(value, label, opts) {
    return String(value === undefined || value === null ? '' : value).trim() === '' ? 0 : num(value, label, opts);
  }

  /** Pay `payment` a month on `balance` at monthly rate r until it is gone. */
  function payoff(balance, r, payment) {
    let bal = balance, months = 0, interest = 0;
    while (bal > 1e-7 && months < 1200) {
      const i = bal * r;
      const pay = Math.min(payment, bal + i);
      if (pay <= i) L.fail('The payment does not cover the monthly interest.');
      interest += i; bal -= pay - i; months++;
    }
    return { months, interest };
  }

  function plan(balance, ratePct, months, lump, extra, chargePct, mode) {
    const r = ratePct / 1200;
    const emi = L.pmt(r, months, balance);
    const before = { emi, months, interest: emi * months - balance };
    const left = balance - lump;
    const charge = lump * chargePct / 100;
    let after;
    if (left <= 1e-7) after = { emi: 0, months: 0, interest: 0 };
    else {
      const newEmi = mode === 'emi' ? L.pmt(r, months, left) : emi;
      const p = payoff(left, r, newEmi + extra);
      after = { emi: newEmi + extra, months: p.months, interest: p.interest };
    }
    const saved = before.interest - after.interest;
    return { before, after, charge, saved, net: saved - charge };
  }

  function ym(m) {
    const y = Math.floor(m / 12), mo = m % 12;
    return `${m} months` + (y ? ` (${y} yr${y > 1 ? 's' : ''}${mo ? ' ' + mo + ' mo' : ''})` : '');
  }

  const spec = {
    inputs: [
      { id: 'balance', label: 'Loan balance outstanding now', type: 'number', value: '1,000,000' },
      { id: 'rate', label: 'Interest rate (% a year, reducing balance)', type: 'number', value: '12' },
      { id: 'months', label: 'Months left', type: 'number', value: '60' },
      { id: 'lump', label: 'Lump-sum prepayment now', type: 'number', value: '200,000' },
      { id: 'extra', label: 'Extra paid every month', type: 'number', value: '0' },
      { id: 'charge', label: 'Prepayment charge (% of lump sum)', type: 'number', value: '0', help: 'Check your loan terms; some banks charge 0% to 5%.' },
      { id: 'mode', label: 'After prepaying, keep', type: 'select', value: 'tenure', options: [{ value: 'tenure', label: 'Same instalment, finish sooner' }, { value: 'emi', label: 'Same end date, smaller instalment' }] }
    ],
    compute(v) {
      const B = num(v.balance, 'Loan balance', { positive: true, max: 1e13 });
      const rate = num(v.rate, 'Interest rate', { min: 0, max: 100 });
      const n = num(v.months, 'Months left', { integer: true, min: 1, max: 600 });
      const lump = optional(v.lump, 'Lump-sum prepayment', { min: 0 });
      const extra = optional(v.extra, 'Extra paid every month', { min: 0 });
      const chargePct = optional(v.charge, 'Prepayment charge', { min: 0, max: 100 });
      if (v.mode !== 'tenure' && v.mode !== 'emi') L.fail('Choose whether to keep the instalment or the end date.');
      if (lump > B + 1e-7) L.fail('The lump sum is more than the loan balance.');
      if (extra > B) L.fail('The extra monthly payment is more than the whole balance.');
      if (lump === 0 && extra === 0) L.fail('Enter a lump-sum prepayment or an extra monthly payment.');
      const p = plan(B, rate, n, lump, extra, chargePct, v.mode);
      const items = [
        { label: 'Interest saved', value: L.fmt(p.saved), highlight: true },
        { label: 'Prepayment charge', value: L.fmt(p.charge) },
        { label: 'Net saving', value: L.fmt(p.net) },
        { label: 'Loan now ends after', value: p.after.months ? ym(p.after.months) : 'Paid off today' },
        { label: 'Months saved', value: String(n - p.after.months) },
        { label: 'New monthly payment', value: L.fmt(p.after.emi) }
      ];
      const note = p.net < 0 ? 'The prepayment charge is more than the interest you save: prepaying costs you money.'
        : rate === 0 ? 'At 0% interest, prepaying only finishes the loan sooner; it saves no interest.'
          : 'Assumes the rate stays fixed and the prepayment is made today. A rupee kept as savings could also earn a return; compare that with this rate.';
      return {
        items,
        table: { caption: 'Before and after', columns: ['', 'Without prepaying', 'With prepaying'], rows: [
          ['Monthly payment', L.fmt(p.before.emi), L.fmt(p.after.emi)],
          ['Months to pay', String(p.before.months), String(p.after.months)],
          ['Total interest', L.fmt(p.before.interest), L.fmt(p.after.interest)],
          ['Lump sum + charge', L.fmt(0), L.fmt(lump + p.charge)],
          ['Total paid from now', L.fmt(B + p.before.interest), L.fmt(B + p.after.interest + p.charge)]
        ] },
        bars: [{ label: 'Interest before', value: p.before.interest, display: L.fmt(p.before.interest, 0) }, { label: 'Interest after', value: p.after.interest, display: L.fmt(p.after.interest, 0) }],
        note
      };
    }
  };
  return { meta, spec, plan, payoff };
});
