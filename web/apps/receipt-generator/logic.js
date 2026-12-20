(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'receipt-generator', name: 'Receipt Generator', tagline: 'Simple payment receipts to print',
    features: ['Received from, amount, purpose and date', 'Cash, cheque, bank transfer, JazzCash or Easypaisa, card', 'Amount in words (Rupees and Paisa)', 'Optional bill total shows the balance still due', 'Print, or save as PDF from the print dialog'] };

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

  const METHODS = { cash: 'Cash', cheque: 'Cheque', bank: 'Bank transfer', wallet: 'Mobile wallet (JazzCash / Easypaisa)', card: 'Card' };
  const NEEDS_REF = { cheque: 'cheque number', bank: 'transaction or reference number', wallet: 'transaction ID' };

  function receipt(v) {
    const by = block(v.business, 'the Received by box', 5);
    if (!by.length) L.fail('Enter your name or business name in the Received by box.');
    const no = clean(v.number);
    if (!no) L.fail('Enter a receipt number, for example R-001.');
    if (no.length > 30) L.fail('The receipt number is too long (over 30 characters).');
    const date = L.parseDate(v.date, 'Receipt date', { minYear: 2000, maxYear: 2100 });
    const from = clean(v.from);
    if (!from) L.fail('Enter who the money was received from.');
    if (from.length > 80) L.fail('The payer name is too long (over 80 characters).');
    const cur = clean(v.currency);
    if (cur.length > 6) L.fail('Keep the currency short, like Rs, PKR or USD.');
    const amount = paisa(v.amount, 'Amount received', 1e10);
    if (amount <= 0) L.fail('Amount received must be greater than 0.');
    const method = L.choice(METHODS, v.method, 'payment method');
    const ref = clean(v.reference);
    if (ref.length > 40) L.fail('The reference number is too long (over 40 characters).');
    if (!ref && L.hasOwn(NEEDS_REF, v.method)) L.fail(`Enter the ${NEEDS_REF[v.method]} for a ${method.toLowerCase()} payment.`);
    const purpose = clean(v.purpose).replace(/[.]+$/, '');
    if (!purpose) L.fail('Enter what the payment is for, for example "Rent for December 2026".');
    if (purpose.length > 150) L.fail('Keep the purpose under 150 characters.');
    let bill = null, before = 0, balance = null;
    if (!blank(v.billTotal)) {
      bill = paisa(v.billTotal, 'Total bill', 1e10);
      before = blank(v.paidBefore) ? 0 : paisa(v.paidBefore, 'Paid before', 1e10);
      if (before > bill) L.fail('Paid before cannot be more than the total bill.');
      balance = bill - before - amount;
    } else if (!blank(v.paidBefore)) L.fail('Enter the total bill too, or leave Paid before empty.');
    return { by, no, date, from, cur, amount, method, ref, purpose, bill, before, balance };
  }

  function status(r) {
    if (r.balance === null) return 'No bill total given';
    if (r.balance === 0) return 'Paid in full';
    return r.balance > 0 ? 'Balance due ' + money(r.balance, r.cur) : 'Paid in advance ' + money(-r.balance, r.cur);
  }

  function render(r) {
    const W = 64, out = [];
    out.push(...r.by, '', padL('PAYMENT RECEIPT', W), padL('Receipt no: ' + r.no, W), padL('Date: ' + nice(r.date), W), '');
    out.push(...wrap(`Received with thanks from ${r.from} the sum of ${money(r.amount, r.cur)} (${amountWords(r.amount, r.cur)}) for ${r.purpose}.`, W));
    out.push('', 'Paid by: ' + r.method + (r.ref ? ', ref ' + r.ref : ''));
    if (r.bill !== null) {
      out.push('', 'Total bill:        ' + padL(money(r.bill, r.cur), 20));
      if (r.before) out.push('Paid before:       ' + padL(money(r.before, r.cur), 20));
      out.push('Paid now:          ' + padL(money(r.amount, r.cur), 20));
      out.push(r.balance >= 0 ? 'Balance due:       ' + padL(money(r.balance, r.cur), 20) : 'Paid in advance:   ' + padL(money(-r.balance, r.cur), 20));
    }
    out.push('', '', padL('______________________', W), padL('Received by', W));
    return out.join('\n');
  }

  const spec = {
    inputs: [
      { id: 'business', label: 'Received by (your name or business)', type: 'textarea', rows: 3, value: 'Khan Properties\nBlock C, Gulshan-e-Iqbal, Karachi' },
      { id: 'number', label: 'Receipt number', type: 'text', value: 'R-001' },
      { id: 'date', label: 'Date', type: 'date', value: () => L.todayISO() },
      { id: 'from', label: 'Received from', type: 'text', value: 'Imran Siddiqui' },
      { id: 'amount', label: 'Amount received', type: 'number', value: '45,000' },
      { id: 'currency', label: 'Currency', type: 'text', value: 'Rs' },
      { id: 'method', label: 'Paid by', type: 'select', value: 'cash', options: Object.keys(METHODS).map(k => ({ value: k, label: METHODS[k] })) },
      { id: 'reference', label: 'Cheque or transaction number', type: 'text', value: '', help: 'Needed for cheque, bank transfer and mobile wallet payments.' },
      { id: 'purpose', label: 'For (purpose)', type: 'text', value: 'Rent for December 2026', wide: true },
      { id: 'billTotal', label: 'Total bill (optional)', type: 'number', value: '', help: 'Fill this in to show the balance still due.' },
      { id: 'paidBefore', label: 'Paid before this receipt (optional)', type: 'number', value: '' }
    ],
    compute(v) {
      const r = receipt(v);
      return {
        items: [{ label: 'Amount received', value: money(r.amount, r.cur), highlight: true },
          { label: 'In words', value: amountWords(r.amount, r.cur) },
          { label: 'Balance', value: status(r) },
          { label: 'Paid by', value: r.method + (r.ref ? ' (' + r.ref + ')' : '') }],
        text: render(r), filename: 'receipt-' + r.no.replace(/[^\w-]+/g, '_') + '.txt',
        note: 'Press Print and choose "Save as PDF" to keep a PDF copy. Sign the printed copy before handing it over.'
      };
    }
  };
  return { meta, spec, receipt, render };
});
