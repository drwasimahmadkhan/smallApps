(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'salary-slip-generator', name: 'Salary Slip Generator', tagline: 'Monthly payslips for staff',
    features: ['Any earnings: basic, house rent, medical, conveyance, overtime, bonus', 'Any deductions: income tax, EOBI, provident fund, loan or advance', 'Unpaid leave cut per day (calendar days or a 30-day month)', 'Net pay with the amount in words', 'Print or save as PDF for the employee'] };

  const blank = x => x === undefined || x === null || String(x).trim() === '';
  const clean = s => String(s === undefined || s === null ? '' : s).replace(/\s+/g, ' ').trim();

  /** Non-empty trimmed lines of a block of text, with limits. */
  function block(s, label, maxLines) {
    const out = String(s === undefined || s === null ? '' : s).split(/\r?\n/).map(clean).filter(Boolean);
    if (out.length > maxLines) L.fail(`Use at most ${maxLines} lines for ${label}.`);
    for (const l of out) if (l.length > 90) L.fail(`A line in ${label} is too long (over 90 characters).`);
    return out;
  }
  /** A money amount as whole paisa; more than 2 decimal places is refused. */
  function paisa(x, label, max) {
    const n = L.num(x, label, { min: 0, max });
    if (Math.abs(n * 100 - Math.round(n * 100)) > 1e-6) L.fail(`${L.sentence(label)} can have at most 2 decimal places.`);
    return Math.round(n * 100);
  }
  /** A quantity as thousandths; more than 3 decimal places is refused. */
  function milli(x, label) {
    const n = L.num(x, label, { positive: true, max: 1e6 });
    if (Math.abs(n * 1000 - Math.round(n * 1000)) > 1e-6) L.fail(`${L.sentence(label)} can have at most 3 decimal places.`);
    return Math.round(n * 1000);
  }
  const money = (p, cur) => (cur ? cur + ' ' : '') + L.fmt(p / 100);
  const qtyText = m => L.fmtSmart(m / 1000, 3);

  const ONES = ['Zero', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine', 'Ten', 'Eleven', 'Twelve', 'Thirteen', 'Fourteen', 'Fifteen', 'Sixteen', 'Seventeen', 'Eighteen', 'Nineteen'];
  const TENS = ['', '', 'Twenty', 'Thirty', 'Forty', 'Fifty', 'Sixty', 'Seventy', 'Eighty', 'Ninety'];
  /** Whole number in words with the Pakistani lakh / crore grouping. */
  function words(n) {
    if (n < 20) return ONES[n];
    if (n < 100) return TENS[Math.floor(n / 10)] + (n % 10 ? ' ' + ONES[n % 10] : '');
    const parts = [];
    const step = (size, name) => { if (n >= size) { parts.push(words(Math.floor(n / size)) + ' ' + name); n %= size; } };
    step(1e7, 'Crore'); step(1e5, 'Lakh'); step(1000, 'Thousand'); step(100, 'Hundred');
    if (n) parts.push(words(n));
    return parts.join(' ');
  }
  /** "Rupees One Thousand and Fifty Paisa Only" for rupees; "USD One Thousand and 50/100 Only" otherwise. */
  function amountWords(p, cur) {
    const whole = Math.floor(p / 100), cents = p % 100;
    if (/^(rs\.?|pkr|₨|rupees?)$/i.test(cur || 'Rs')) return 'Rupees ' + words(whole) + (cents ? ' and ' + words(cents) + ' Paisa' : '') + ' Only';
    return (cur ? cur + ' ' : '') + words(whole) + (cents ? ' and ' + String(cents).padStart(2, '0') + '/100' : '') + ' Only';
  }

  const pad = (s, n) => (s.length >= n ? s : s + ' '.repeat(n - s.length));
  const padL = (s, n) => (s.length >= n ? s : ' '.repeat(n - s.length) + s);
  function wrap(s, w) {
    const out = []; let line = '';
    for (const word of s.split(' ')) {
      if (line && line.length + 1 + word.length > w) { out.push(line); line = ''; }
      let wd = word;
      while (wd.length > w) { out.push(wd.slice(0, w)); wd = wd.slice(w); }
      line = line ? line + ' ' + wd : wd;
    }
    out.push(line);
    return out;
  }
  const nice = d => `${d.getUTCDate()} ${L.MONTHS[d.getUTCMonth()].slice(0, 3)} ${d.getUTCFullYear()}`;

  const BASIS = { calendar: 'Calendar days in the month', thirty: '30 days' };

  function parseMonth(s) {
    const m = /^(\d{4})-(\d{1,2})$/.exec(clean(s));
    if (!m) L.fail('Enter the month as YYYY-MM, for example 2026-12.');
    const y = +m[1], mo = +m[2];
    if (mo < 1 || mo > 12) L.fail('The month must be between 01 and 12.');
    if (y < 2000 || y > 2100) L.fail('The year must be between 2000 and 2100.');
    return { y, m0: mo - 1, days: L.daysInMonth(y, mo - 1), name: L.MONTHS[mo - 1] + ' ' + y };
  }

  function components(rows, label) {
    const list = (rows || []).filter(r => !(blank(r.name) && blank(r.amount))).map((r, i) => {
      const name = clean(r.name);
      if (!name) L.fail(`${label} line ${i + 1}: enter a name, for example Basic salary.`);
      if (name.length > 22) L.fail(`${label} line ${i + 1}: keep the name to 22 characters so it fits on the slip.`);
      return { name, amount: paisa(r.amount, `${label.toLowerCase()} line ${i + 1} amount`, 1e9) };
    });
    if (list.length > 20) L.fail(`Use at most 20 ${label.toLowerCase()} lines.`);
    return list;
  }

  function slip(v) {
    const company = block(v.company, 'the company box', 5);
    if (!company.length) L.fail('Enter the company name at the top.');
    const name = clean(v.employee);
    if (!name) L.fail('Enter the employee name.');
    if (name.length > 60) L.fail('The employee name is too long (over 60 characters).');
    const designation = clean(v.designation), id = clean(v.empId);
    if (designation.length > 60 || id.length > 30) L.fail('Keep the designation under 60 and the employee ID under 30 characters.');
    const month = parseMonth(v.month);
    L.choice(BASIS, v.basis, 'day basis');
    const basisDays = v.basis === 'thirty' ? 30 : month.days;
    const unpaidDays = blank(v.unpaid) ? 0 : L.num(v.unpaid, 'Unpaid leave days', { min: 0, max: basisDays });
    if (Math.abs(unpaidDays * 2 - Math.round(unpaidDays * 2)) > 1e-9) L.fail('Unpaid leave days must be whole or half days, like 1 or 1.5.');
    const earnings = components(v.earnings, 'Earnings');
    if (!earnings.length) L.fail('Add at least one earning, such as Basic salary.');
    const deductions = components(v.deductions, 'Deductions');
    const gross = earnings.reduce((a, e) => a + e.amount, 0);
    const unpaid = Math.round(gross * unpaidDays / basisDays);
    const listed = deductions.reduce((a, d) => a + d.amount, 0);
    const totalDed = listed + unpaid;
    if (totalDed > gross) L.fail(`Deductions (${L.fmt(totalDed / 100)}) are more than the earnings (${L.fmt(gross / 100)}). Check the amounts.`);
    const cur = clean(v.currency);
    if (cur.length > 6) L.fail('Keep the currency short, like Rs or PKR.');
    const payMode = clean(v.payMode);
    if (payMode.length > 60) L.fail('Keep the payment details under 60 characters.');
    return { company, name, designation, id, month, basisDays, unpaidDays, earnings, deductions, gross, unpaid, totalDed, net: gross - totalDed, cur, payMode };
  }

  function render(s) {
    const W = 72, half = 36, out = [];
    out.push(...s.company, '', 'SALARY SLIP for ' + s.month.name, '');
    out.push('Employee:    ' + s.name + (s.id ? '   (ID ' + s.id + ')' : ''));
    if (s.designation) out.push('Designation: ' + s.designation);
    out.push(`Days paid:   ${L.fmtSmart(s.basisDays - s.unpaidDays, 1)} of ${s.basisDays}` + (s.unpaidDays ? ` (${L.fmtSmart(s.unpaidDays, 1)} unpaid)` : ''), '');
    const ded = s.deductions.slice();
    if (s.unpaid) ded.push({ name: `Unpaid leave ${L.fmtSmart(s.unpaidDays, 1)}d`, amount: s.unpaid });
    out.push(pad('EARNINGS', half) + 'DEDUCTIONS', '-'.repeat(W));
    const row = (x) => x ? pad(x.name, 23) + padL(L.fmt(x.amount / 100), 12) : ' '.repeat(35);
    for (let i = 0; i < Math.max(s.earnings.length, ded.length); i++) out.push((row(s.earnings[i]) + ' ' + row(ded[i])).replace(/\s+$/, ''));
    out.push('-'.repeat(W), pad('Gross earnings', 23) + padL(L.fmt(s.gross / 100), 12) + ' ' + pad('Total deductions', 23) + padL(L.fmt(s.totalDed / 100), 12), '');
    out.push('NET PAY: ' + money(s.net, s.cur), ...wrap('In words: ' + amountWords(s.net, s.cur), W));
    if (s.payMode) out.push('Paid by: ' + s.payMode);
    out.push('', '', pad('______________________', half) + '______________________', pad('Employer', half) + 'Employee');
    return out.join('\n');
  }

  const thisMonth = () => L.todayISO().slice(0, 7);
  const spec = {
    inputs: [
      { id: 'company', label: 'Company (name and address)', type: 'textarea', rows: 2, value: 'Green Valley Foods\nI-9 Industrial Area, Islamabad' },
      { id: 'employee', label: 'Employee name', type: 'text', value: 'Ayesha Malik' },
      { id: 'designation', label: 'Designation', type: 'text', value: 'Accounts Officer' },
      { id: 'empId', label: 'Employee ID', type: 'text', value: 'GVF-014' },
      { id: 'month', label: 'Month (YYYY-MM)', type: 'text', value: thisMonth },
      { id: 'earnings', label: 'Earnings', type: 'rows', rowName: 'earning', wide: true, columns: [{ id: 'name', label: 'Earning', placeholder: 'Basic salary' }, { id: 'amount', label: 'Amount', type: 'number' }],
        value: [{ name: 'Basic salary', amount: '60,000' }, { name: 'House rent allowance', amount: '27,000' }, { name: 'Medical allowance', amount: '6,000' }, { name: 'Conveyance', amount: '5,000' }] },
      { id: 'deductions', label: 'Deductions', type: 'rows', rowName: 'deduction', wide: true, columns: [{ id: 'name', label: 'Deduction', placeholder: 'Income tax' }, { id: 'amount', label: 'Amount', type: 'number' }],
        value: [{ name: 'Income tax', amount: '1,500' }, { name: 'EOBI', amount: '370' }],
        help: 'Example amounts. Enter the tax and EOBI actually deducted for this employee.' },
      { id: 'unpaid', label: 'Unpaid leave days', type: 'number', value: '0' },
      { id: 'basis', label: 'Pay for one day = monthly earnings divided by', type: 'select', value: 'calendar', options: Object.keys(BASIS).map(k => ({ value: k, label: BASIS[k] })) },
      { id: 'currency', label: 'Currency', type: 'text', value: 'Rs' },
      { id: 'payMode', label: 'Paid by (optional)', type: 'text', value: 'Bank transfer' }
    ],
    compute(v) {
      const s = slip(v);
      return {
        items: [{ label: 'Net pay', value: money(s.net, s.cur), highlight: true },
          { label: 'Gross earnings', value: money(s.gross, s.cur) },
          { label: 'Total deductions', value: money(s.totalDed, s.cur) },
          { label: 'Unpaid leave cut', value: s.unpaid ? `${money(s.unpaid, s.cur)} for ${L.fmtSmart(s.unpaidDays, 1)} day(s) of ${s.basisDays}` : 'None' },
          { label: 'In words', value: amountWords(s.net, s.cur) }],
        text: render(s), filename: 'salary-slip-' + s.name.replace(/[^\w-]+/g, '_') + '-' + clean(v.month) + '.txt',
        note: 'Unpaid leave is cut from the whole monthly earnings. Press Print and choose "Save as PDF" for a PDF copy.'
      };
    }
  };
  return { meta, spec, slip, render };
});
