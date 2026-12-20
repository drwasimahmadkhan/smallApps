(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'number-to-words',
    name: 'Number to Words',
    tagline: 'Write numbers in English words for cheques',
    features: ['Lakh and crore (Pakistan, India) or million and billion', 'Cheque wording: "Rupees … and … Paisa Only"',
      'Rupees, dollars, pounds, dirhams or riyals', 'Shows the amount grouped both ways to double-check the digits']
  };

  const ONES = ['Zero', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine', 'Ten', 'Eleven', 'Twelve', 'Thirteen',
    'Fourteen', 'Fifteen', 'Sixteen', 'Seventeen', 'Eighteen', 'Nineteen'];
  const TENS = ['', '', 'Twenty', 'Thirty', 'Forty', 'Fifty', 'Sixty', 'Seventy', 'Eighty', 'Ninety'];
  const CURRENCIES = {
    pkr: ['Rupees', 'Paisa', 'Paisa'], usd: ['Dollars', 'Cents', 'Cent'], gbp: ['Pounds', 'Pence', 'Penny'],
    aed: ['Dirhams', 'Fils', 'Fils'], sar: ['Riyals', 'Halalas', 'Halala']
  };
  const MAX_DIGITS = 15; // up to 999,999,999,999,999 (exact in JavaScript numbers)

  function under100(n) { return n < 20 ? ONES[n] : TENS[Math.floor(n / 10)] + (n % 10 ? '-' + ONES[n % 10] : ''); }
  function under1000(n, and) {
    const h = Math.floor(n / 100), r = n % 100;
    const parts = [];
    if (h) parts.push(ONES[h] + ' Hundred');
    if (r) parts.push((h && and ? 'and ' : '') + under100(r));
    return parts.join(' ');
  }

  /** Words for a whole number 0..999,999,999,999,999. system: 'south' (lakh/crore) or 'intl'. */
  function words(n, system, and) {
    if (n === 0) return 'Zero';
    const out = [];
    if (system === 'south') {
      if (n >= 1e7) { out.push(words(Math.floor(n / 1e7), 'south', and) + ' Crore'); n %= 1e7; }
      const lakh = Math.floor(n / 1e5), th = Math.floor(n % 1e5 / 1e3), rest = n % 1000;
      if (lakh) out.push(under100(lakh) + ' Lakh');
      if (th) out.push(under100(th) + ' Thousand');
      if (rest) out.push(under1000(rest, and));
    } else {
      const scales = ['', ' Thousand', ' Million', ' Billion', ' Trillion'];
      const groups = [];
      for (let i = 0; n > 0; i++) { groups.push([n % 1000, i]); n = Math.floor(n / 1000); }
      for (const [g, i] of groups.reverse()) if (g) out.push(under1000(g, and) + scales[i]);
    }
    return out.join(' ');
  }

  /** Parse "1,23,456.75" or "-12.5" exactly as digit strings. */
  function parseAmount(raw) {
    const s = String(raw === undefined || raw === null ? '' : raw).trim().replace(/[,\s]/g, '').replace(/^Rs\.?/i, '');
    if (s === '') L.fail('Enter a number.');
    const m = /^(-?)(\d*)(?:\.(\d*))?$/.exec(s);
    if (!m || (m[2] === '' && !m[3])) L.fail('Enter a valid number, using digits only (for example 1,25,000.50).');
    const int = m[2].replace(/^0+(?=\d)/, '') || '0';
    if (int.length > MAX_DIGITS) L.fail('The number is too large: up to 15 digits before the decimal point.');
    return { neg: m[1] === '-', int: Number(int), intStr: int, frac: m[3] || '' };
  }

  function group(intStr, system) {
    if (system === 'intl' || intStr.length <= 3) return intStr.replace(/\B(?=(\d{3})+(?!\d))/g, ',');
    const last = intStr.slice(-3), head = intStr.slice(0, -3);
    return head.replace(/\B(?=(\d{2})+(?!\d))/g, ',') + ',' + last;
  }

  function toWords(raw, o) {
    const p = parseAmount(raw);
    const and = !!o.and;
    let text;
    if (o.style === 'cheque') {
      if (p.neg) L.fail('A cheque amount cannot be negative.');
      if (p.frac.length > 2) L.fail('A cheque amount can have at most 2 decimal places.');
      const cur = CURRENCIES[o.currency];
      if (!cur) L.fail('Choose a currency.');
      const sub = p.frac === '' ? 0 : Number(p.frac.padEnd(2, '0'));
      const subWords = sub ? `${under100(sub)} ${sub === 1 ? cur[2] : cur[1]}` : '';
      if (p.int === 0 && sub) text = `${subWords} Only`;
      else text = `${cur[0]} ${words(p.int, o.system, and)}${subWords ? ' and ' + subWords : ''} Only`;
    } else {
      if (p.frac.length > 9) L.fail('Use at most 9 decimal places.');
      text = (p.neg && (p.int || /[1-9]/.test(p.frac)) ? 'Minus ' : '') + words(p.int, o.system, and) +
        (p.frac ? ' Point ' + p.frac.split('').map(d => ONES[+d]).join(' ') : '');
    }
    if (o.caps === 'upper') text = text.toUpperCase();
    else if (o.caps === 'sentence') text = text.charAt(0) + text.slice(1).toLowerCase();
    return { text, parsed: p };
  }

  const spec = {
    inputs: [
      { id: 'amount', label: 'Amount or number', type: 'text', value: '1,234,567.50' },
      { id: 'system', label: 'Number system', type: 'select', value: 'south', options: [{ value: 'south', label: 'Lakh and crore' }, { value: 'intl', label: 'Million and billion' }] },
      { id: 'style', label: 'Write as', type: 'select', value: 'cheque', options: [{ value: 'cheque', label: 'Cheque amount (… Only)' }, { value: 'plain', label: 'Plain number' }] },
      { id: 'currency', label: 'Currency (cheques)', type: 'select', value: 'pkr', options: [{ value: 'pkr', label: 'Rupees and Paisa' }, { value: 'usd', label: 'Dollars and Cents' }, { value: 'gbp', label: 'Pounds and Pence' }, { value: 'aed', label: 'Dirhams and Fils' }, { value: 'sar', label: 'Riyals and Halalas' }] },
      { id: 'caps', label: 'Letters', type: 'select', value: 'title', options: [{ value: 'title', label: 'Title Case' }, { value: 'upper', label: 'UPPER CASE' }, { value: 'sentence', label: 'Sentence case' }] },
      { id: 'and', label: 'Write "and" after hundred (One Hundred and Five)', type: 'checkbox', value: false }
    ],
    compute(v) {
      if (!['south', 'intl'].includes(v.system)) L.fail('Choose a number system.');
      if (!['cheque', 'plain'].includes(v.style)) L.fail('Choose how to write the number.');
      const r = toWords(v.amount, v);
      const frac = r.parsed.frac ? '.' + r.parsed.frac : '';
      const sign = r.parsed.neg ? '-' : '';
      const other = v.system === 'south' ? 'intl' : 'south';
      return {
        items: [
          { label: 'In words', value: r.text },
          { label: v.system === 'south' ? 'Digits (lakh grouping)' : 'Digits (international grouping)', value: sign + group(r.parsed.intStr, v.system) + frac },
          { label: v.system === 'south' ? 'Digits (international grouping)' : 'Digits (lakh grouping)', value: sign + group(r.parsed.intStr, other) + frac },
          { label: v.system === 'south' ? 'In millions' : 'In lakh and crore', value: toWords(v.amount, Object.assign({}, v, { system: other })).text }
        ],
        text: r.text
      };
    }
  };
  return { meta, spec, words, toWords, group };
});
