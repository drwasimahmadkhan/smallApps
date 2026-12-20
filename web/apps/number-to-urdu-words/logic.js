(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'number-to-urdu-words',
    name: 'Number to Urdu Words',
    tagline: 'Write amounts in Urdu words',
    features: ['Every number from 1 to 99 spelled as it is said in Urdu', 'سو، ہزار، لاکھ، کروڑ، ارب اور کھرب',
      'Rupees and paisa (روپے اور پیسے) with optional صرف', 'Urdu digits and the English wording to double-check']
  };

  // 0..99: Urdu numbers are irregular, so each one is listed.
  const U = ('صفر ایک دو تین چار پانچ چھ سات آٹھ نو دس گیارہ بارہ تیرہ چودہ پندرہ سولہ سترہ اٹھارہ انیس ' +
    'بیس اکیس بائیس تئیس چوبیس پچیس چھبیس ستائیس اٹھائیس انتیس تیس اکتیس بتیس تینتیس چونتیس پینتیس چھتیس سینتیس اڑتیس انتالیس ' +
    'چالیس اکتالیس بیالیس تینتالیس چوالیس پینتالیس چھیالیس سینتالیس اڑتالیس انچاس پچاس اکیاون باون ترپن چون پچپن چھپن ستاون اٹھاون انسٹھ ' +
    'ساٹھ اکسٹھ باسٹھ تریسٹھ چونسٹھ پینسٹھ چھیاسٹھ سڑسٹھ اڑسٹھ انہتر ستر اکہتر بہتر تہتر چوہتر پچہتر چھہتر ستتر اٹھہتر اناسی ' +
    'اسی اکیاسی بیاسی تراسی چوراسی پچاسی چھیاسی ستاسی اٹھاسی نواسی نوے اکانوے بانوے ترانوے چورانوے پچانوے چھیانوے ستانوے اٹھانوے ننانوے').split(' ');
  const EN = ['Zero', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine', 'Ten', 'Eleven', 'Twelve', 'Thirteen', 'Fourteen', 'Fifteen', 'Sixteen', 'Seventeen', 'Eighteen', 'Nineteen'];
  const EN10 = ['', '', 'Twenty', 'Thirty', 'Forty', 'Fifty', 'Sixty', 'Seventy', 'Eighty', 'Ninety'];
  const DIGITS = '۰۱۲۳۴۵۶۷۸۹';
  const MAX_DIGITS = 15;

  /** Urdu words for a whole number, South Asian scales up to کھرب (10^11), repeated above that. */
  function urdu(n) {
    if (n === 0) return U[0];
    const out = [];
    if (n >= 1e11) { out.push(urdu(Math.floor(n / 1e11)) + ' کھرب'); n %= 1e11; }
    const steps = [[1e9, 'ارب'], [1e7, 'کروڑ'], [1e5, 'لاکھ'], [1e3, 'ہزار'], [100, 'سو']];
    for (const [size, word] of steps) {
      const k = Math.floor(n / size);
      if (k) { out.push(U[k] + ' ' + word); n %= size; }
    }
    if (n) out.push(U[n]);
    return out.join(' ');
  }

  function english(n) {
    const u100 = x => x < 20 ? EN[x] : EN10[Math.floor(x / 10)] + (x % 10 ? '-' + EN[x % 10] : '');
    if (n === 0) return 'Zero';
    const out = [];
    if (n >= 1e7) { out.push(english(Math.floor(n / 1e7)) + ' Crore'); n %= 1e7; }
    for (const [size, word] of [[1e5, 'Lakh'], [1e3, 'Thousand'], [100, 'Hundred']]) {
      const k = Math.floor(n / size);
      if (k) { out.push(u100(k) + ' ' + word); n %= size; }
    }
    if (n) out.push(u100(n));
    return out.join(' ');
  }

  function parseAmount(raw) {
    const s = String(raw === undefined || raw === null ? '' : raw).trim().replace(/[,،\s]/g, '').replace(/^Rs\.?/i, '')
      .replace(/[۰-۹]/g, d => String(DIGITS.indexOf(d))).replace(/[٠-٩]/g, d => String(d.charCodeAt(0) - 0x660)).replace(/٫/g, '.');
    if (s === '') L.fail('Enter a number.');
    const m = /^(-?)(\d*)(?:\.(\d*))?$/.exec(s);
    if (!m || (m[2] === '' && !m[3])) L.fail('Enter a valid number using digits, for example 1,25,000.50.');
    const intStr = m[2].replace(/^0+(?=\d)/, '') || '0';
    if (intStr.length > MAX_DIGITS) L.fail('The number is too large: up to 15 digits before the decimal point.');
    return { neg: m[1] === '-', int: Number(intStr), intStr, frac: m[3] || '' };
  }

  function lakhGroup(intStr) {
    if (intStr.length <= 3) return intStr;
    return intStr.slice(0, -3).replace(/\B(?=(\d{2})+(?!\d))/g, ',') + ',' + intStr.slice(-3);
  }
  const toUrduDigits = s => String(s).replace(/\d/g, d => DIGITS[+d]);

  function convert(raw, style, only) {
    const p = parseAmount(raw);
    let ur, en;
    if (style === 'amount') {
      if (p.neg) L.fail('An amount of money cannot be negative.');
      if (p.frac.length > 2) L.fail('Paisa can have at most 2 decimal places.');
      const paisa = p.frac === '' ? 0 : Number(p.frac.padEnd(2, '0'));
      const rs = `${urdu(p.int)} ${p.int === 1 ? 'روپیہ' : 'روپے'}`;
      const ps = paisa ? `${U[paisa]} ${paisa === 1 ? 'پیسہ' : 'پیسے'}` : '';
      ur = p.int === 0 && paisa ? ps : rs + (ps ? ' اور ' + ps : '');
      if (only) ur += ' صرف';
      en = (p.int === 0 && paisa ? '' : `Rupees ${english(p.int)}`) + (paisa ? `${p.int ? ' and ' : ''}${english(paisa)} Paisa` : '') + (only ? ' Only' : '');
    } else {
      if (p.frac.length > 9) L.fail('Use at most 9 decimal places.');
      const minus = p.neg && (p.int || /[1-9]/.test(p.frac));
      ur = (minus ? 'منفی ' : '') + urdu(p.int) + (p.frac ? ' اعشاریہ ' + p.frac.split('').map(d => U[+d]).join(' ') : '');
      en = (minus ? 'Minus ' : '') + english(p.int) + (p.frac ? ' Point ' + p.frac.split('').map(d => EN[+d]).join(' ') : '');
    }
    return { ur, en, p };
  }

  const spec = {
    inputs: [
      { id: 'amount', label: 'Amount or number', type: 'text', value: '1,25,000' },
      { id: 'style', label: 'Write as', type: 'select', value: 'amount', options: [{ value: 'amount', label: 'Rupees and paisa (روپے)' }, { value: 'plain', label: 'Plain number' }] },
      { id: 'only', label: 'Add صرف (only) at the end, as on cheques and receipts', type: 'checkbox', value: false }
    ],
    compute(v) {
      if (v.style !== 'amount' && v.style !== 'plain') L.fail('Choose how to write the number.');
      const r = convert(v.amount, v.style, !!v.only && v.style === 'amount');
      const digits = (r.p.neg ? '-' : '') + lakhGroup(r.p.intStr) + (r.p.frac ? '.' + r.p.frac : '');
      return {
        items: [
          { label: 'Urdu words', value: r.ur },
          { label: 'Urdu digits', value: toUrduDigits(digits) },
          { label: 'Digits', value: digits },
          { label: 'In English (to check)', value: r.en }
        ],
        text: r.ur
      };
    }
  };
  return { meta, spec, urdu, english, convert };
});
