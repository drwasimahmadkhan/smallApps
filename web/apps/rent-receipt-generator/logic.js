(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'rent-receipt-generator', name: 'Rent Receipt Generator', tagline: 'Monthly rent receipts',
    features: ['One receipt per month for up to 24 months at once', 'Amount in figures and in words (lakh and crore)', 'Numbered receipts with the date rent was received', 'Copy, download or print, ready to sign']
  };

  const MODES = { cash: 'in cash', bank: 'by bank transfer', cheque: 'by cheque', online: 'by mobile wallet / online payment' };
  const ONES = ['', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine', 'Ten', 'Eleven', 'Twelve', 'Thirteen', 'Fourteen', 'Fifteen', 'Sixteen', 'Seventeen', 'Eighteen', 'Nineteen'];
  const TENS = ['', '', 'Twenty', 'Thirty', 'Forty', 'Fifty', 'Sixty', 'Seventy', 'Eighty', 'Ninety'];

  function under100(n) { return n < 20 ? ONES[n] : TENS[Math.floor(n / 10)] + (n % 10 ? '-' + ONES[n % 10] : ''); }
  function under1000(n) {
    const h = Math.floor(n / 100), r = n % 100;
    return [h ? ONES[h] + ' Hundred' : '', r ? under100(r) : ''].filter(Boolean).join(' ');
  }
  /** Whole rupees in words using crore, lakh and thousand: 125000 -> "One Lakh Twenty-Five Thousand". */
  function words(n) {
    if (n === 0) return 'Zero';
    const parts = [[Math.floor(n / 1e7), 'Crore'], [Math.floor(n % 1e7 / 1e5), 'Lakh'], [Math.floor(n % 1e5 / 1000), 'Thousand']];
    const out = parts.filter(p => p[0]).map(p => under1000(p[0]) + ' ' + p[1]);
    if (n % 1000) out.push(under1000(n % 1000));
    return out.join(' ');
  }
  function amountWords(rupees) {
    const paisa = Math.round(rupees * 100) % 100, whole = Math.round(rupees * 100 - paisa) / 100;
    return 'Rupees ' + words(whole) + (paisa ? ' and ' + words(paisa) + ' Paisa' : '') + ' Only';
  }
  function blank(x) { return x === undefined || x === null || String(x).trim() === ''; }
  function need(x, label, max) {
    const s = String(x === undefined || x === null ? '' : x).trim().replace(/\s+/g, ' ');
    if (!s) L.fail(`Enter the ${label}.`);
    if (s.length > max) L.fail(`Keep the ${label} under ${max} characters.`);
    return s;
  }

  const spec = {
    inputs: [
      { id: 'tenant', label: 'Tenant name (rent received from)', type: 'text', value: 'Bilal Ahmed' },
      { id: 'landlord', label: 'Landlord name (received by)', type: 'text', value: 'Tariq Mehmood' },
      { id: 'address', label: 'Rented property address', type: 'text', value: 'House 12, Street 4, G-11/2, Islamabad', wide: true },
      { id: 'rent', label: 'Monthly rent (Rs)', type: 'number', value: '45000' },
      { id: 'first', label: 'First month (YYYY-MM)', type: 'text', value: () => L.todayISO().slice(0, 7) },
      { id: 'months', label: 'Number of monthly receipts', type: 'number', value: '1' },
      { id: 'day', label: 'Day of the month rent was received', type: 'number', value: '5' },
      { id: 'mode', label: 'Paid', type: 'select', value: 'cash', options: [{ value: 'cash', label: 'In cash' }, { value: 'bank', label: 'By bank transfer' }, { value: 'cheque', label: 'By cheque' }, { value: 'online', label: 'By mobile wallet / online' }] },
      { id: 'startNo', label: 'First receipt number', type: 'number', value: '1' }
    ],
    compute(v) {
      const tenant = need(v.tenant, 'tenant name', 80), landlord = need(v.landlord, 'landlord name', 80), address = need(v.address, 'property address', 200).replace(/[.\s]+$/, '');
      const rent = L.num(v.rent, 'the monthly rent', { positive: true, max: 1e8 });
      if (Math.abs(rent * 100 - Math.round(rent * 100)) > 1e-6) L.fail('Enter the rent in rupees with at most 2 decimal places (paisa).');
      const m = /^(\d{4})-(\d{2})$/.exec(String(v.first || '').trim());
      if (!m || +m[2] < 1 || +m[2] > 12) L.fail('Enter the first month as YYYY-MM, for example 2026-01.');
      const y = +m[1];
      if (y < 1950 || y > 2200) L.fail('The first month must be between the years 1950 and 2200.');
      const months = L.num(blank(v.months) ? '1' : v.months, 'number of receipts', { min: 1, max: 24, integer: true });
      const day = L.num(blank(v.day) ? '1' : v.day, 'day rent was received', { min: 1, max: 31, integer: true });
      const how = L.choice(MODES, String(v.mode || 'cash'), 'payment method');
      const startNo = L.num(blank(v.startNo) ? '1' : v.startNo, 'first receipt number', { min: 1, max: 999999, integer: true });
      const inWords = amountWords(rent), fig = 'Rs ' + L.fmt(rent, Number.isInteger(rent) ? 0 : 2);
      const rule = '-'.repeat(64);
      const receipts = [], rows = [];
      let moved = 0;
      for (let i = 0; i < months; i++) {
        const mi = +m[2] - 1 + i, yy = y + Math.floor(mi / 12), mm = mi % 12;
        const dd = Math.min(day, L.daysInMonth(yy, mm));
        if (dd !== day) moved++;
        const paid = new Date(Date.UTC(yy, mm, dd)), period = `${L.MONTHS[mm]} ${yy}`, no = startNo + i;
        rows.push([String(no), period, L.formatDate(paid), L.fmt(rent, 2)]);
        receipts.push([
          `RENT RECEIPT No. ${no}`,
          `Date: ${paid.getUTCDate()} ${L.MONTHS[mm]} ${yy}`,
          '',
          `Received from ${tenant} the sum of ${fig}`,
          `(${inWords}) ${how}`,
          `as rent for the month of ${period}`,
          `for the property at ${address}.`,
          '',
          `Received by: ${landlord}`,
          'Signature: ______________________'
        ].join('\n'));
      }
      const total = rent * months;
      const lastMi = +m[2] - 2 + months, lastY = y + Math.floor(lastMi / 12), lastM = lastMi % 12;
      return {
        items: [
          { label: 'Receipts', value: `${months} (No. ${startNo} to ${startNo + months - 1})` },
          { label: 'Period', value: months === 1 ? `${L.MONTHS[+m[2] - 1]} ${y}` : `${L.MONTHS[+m[2] - 1]} ${y} to ${L.MONTHS[lastM]} ${lastY}` },
          { label: 'Rent each month', value: `${fig} (${inWords})` },
          { label: 'Total rent received', value: 'Rs ' + L.fmt(total, Number.isInteger(total) ? 0 : 2) }
        ],
        text: receipts.join('\n' + rule + '\n'),
        filename: 'rent-receipts.txt',
        table: { caption: 'Receipt list', columns: ['No.', 'Rent for', 'Received on', 'Amount (Rs)'], rows },
        note: (moved ? `Day ${day} does not exist in every month, so ${moved} receipt${moved === 1 ? ' is' : 's are'} dated the last day of the month. ` : '') +
          'Print and sign each receipt. Some landlords also add a revenue stamp or their CNIC number by hand where a receipt is needed for official use.'
      };
    }
  };
  return { meta, spec, words, amountWords };
});
