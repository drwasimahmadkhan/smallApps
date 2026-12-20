(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'scientific-notation-converter', name: 'Scientific Notation Converter', tagline: 'Standard and scientific notation',
    features: ['Reads 0.00045, 6.022e23 or 6.022 × 10^23', 'Scientific, E, engineering and full standard form', 'Round to any number of significant figures', 'Exact digit handling: no floating-point noise', 'Convert a whole list at once'] };

  const SUP = { '-': '⁻', 0: '⁰', 1: '¹', 2: '²', 3: '³', 4: '⁴', 5: '⁵', 6: '⁶', 7: '⁷', 8: '⁸', 9: '⁹' };
  const UNSUP = { '⁻': '-', '⁺': '+', '⁰': '0', '¹': '1', '²': '2', '³': '3', '⁴': '4', '⁵': '5', '⁶': '6', '⁷': '7', '⁸': '8', '⁹': '9' };
  const MAX_EXP = 1000;

  /**
   * Read a number typed in standard form (1,250.5), E notation (6.02e23) or times-ten form
   * (6.02 × 10^23, 6.02x10⁻⁵). Works on the digits as text so nothing is lost to rounding.
   * Returns { sign, digits, exp, zero, ambiguous }: the value is d1.d2d3... × 10^exp,
   * where digits holds every significant digit.
   */
  function parse(text) {
    const raw = String(text === undefined || text === null ? '' : text).trim();
    if (!raw) L.fail('Enter a number.');
    if (raw.length > 200) L.fail('A number can be at most 200 characters long.');
    let s = raw.replace(/[−–]/g, '-').replace(/\s+/g, '');
    let mant = s, e = 0, hadExp = false;
    let m = /^(.*?)(?:[x×*·X]10(?:(?:\^|\*\*)([+-]?\d+)|([⁺⁻]?[⁰¹²³⁴⁵⁶⁷⁸⁹]+)))$/.exec(s);
    if (m) m = [m[0], m[1], m[2] !== undefined ? m[2] : m[3]];
    if (!m) m = /^(.*?)[eE]([+-]?\d+)$/.exec(s);
    if (!m && /^10(?:\^|\*\*)([+-]?\d+)$/.test(s)) m = [s, '1', /^10(?:\^|\*\*)([+-]?\d+)$/.exec(s)[1]];
    if (m) {
      mant = m[1]; hadExp = true;
      const es = m[2].replace(/./g, c => UNSUP[c] !== undefined ? UNSUP[c] : c);
      if (!/^[+-]?\d+$/.test(es) || es.replace(/^[+-]/, '').length > 6) L.fail(`"${raw}" has an exponent that is not a whole number.`);
      e = Number(es);
    }
    if (mant.indexOf(',') !== -1) {
      const r = L.readNumber(mant);
      if (r.error) L.fail(`Commas in "${raw}" may only group thousands, like 1,234,567. Use a point for decimals.`);
      mant = mant.replace(/,/g, '');
    }
    const mm = /^([+-]?)(\d*)(?:\.(\d*))?$/.exec(mant);
    if (!mm && /[x×*·X]10\d/.test(mant)) L.fail(`"${raw}" is unclear: write the power with ^, like 2 × 10^5, so it is not read as 2 × 105.`);
    if (!mm || (mm[2] + (mm[3] || '')) === '') L.fail(`"${raw}" is not a number. Try 0.00045, 6.022e23 or 6.022 × 10^23.`);
    const sign = mm[1] === '-' ? '-' : '';
    const intPart = mm[2], frac = mm[3] || '', hasPoint = mant.indexOf('.') !== -1;
    let all = (intPart + frac).replace(/^0+/, '');
    if (all === '') return { sign: '', digits: '', exp: 0, zero: true, ambiguous: false };
    // value = all × 10^(e - frac.length); exponent of the leading digit:
    const exp = e - frac.length + all.length - 1;
    let ambiguous = false;
    if (!hasPoint && !hadExp && /0$/.test(all)) {
      // 1200 typed without a point: trailing zeros are placeholders, not measured digits.
      all = all.replace(/0+$/, ''); ambiguous = true;
    }
    if (Math.abs(exp) > MAX_EXP) L.fail(`"${raw}" is too large or too small: the power of ten must be between -${MAX_EXP} and ${MAX_EXP}.`);
    return { sign, digits: all, exp, zero: false, ambiguous };
  }

  /** Round (half away from zero) or pad a parsed number to sf significant figures. */
  function toSigFigs(n, sf) {
    if (n.zero) return n;
    let d = n.digits, exp = n.exp;
    if (d.length > sf) {
      const up = d.charCodeAt(sf) - 48 >= 5;
      d = d.slice(0, sf);
      if (up) {
        const arr = d.split('').map(Number);
        let i = arr.length - 1;
        while (i >= 0) { arr[i]++; if (arr[i] < 10) break; arr[i] = 0; i--; }
        if (i < 0) { arr.unshift(1); arr.pop(); exp++; }
        d = arr.join('');
      }
    } else d = d + '0'.repeat(sf - d.length);
    return { sign: n.sign, digits: d, exp, zero: false, ambiguous: false };
  }

  function power(e, style) { return style === 'caret' ? '10^' + e : '10' + String(e).replace(/./g, c => SUP[c]); }
  function mantissa(d, intDigits) {
    const a = d.length < intDigits ? d + '0'.repeat(intDigits - d.length) : d;
    const rest = a.slice(intDigits);
    return a.slice(0, intDigits) + (rest ? '.' + rest : '');
  }
  function scientific(n, style) { return n.zero ? '0' : n.sign + mantissa(n.digits, 1) + ' × ' + power(n.exp, style); }
  function eNotation(n) { return n.zero ? '0' : n.sign + mantissa(n.digits, 1) + 'e' + (n.exp < 0 ? '-' : '+') + Math.abs(n.exp); }
  function engineering(n, style) {
    if (n.zero) return '0';
    const e3 = Math.floor(n.exp / 3) * 3;
    return n.sign + mantissa(n.digits, n.exp - e3 + 1) + ' × ' + power(e3, style);
  }
  /** Full decimal form with thousands grouping in the whole-number part. */
  function standard(n) {
    if (n.zero) return '0';
    if (n.exp > 100 || n.exp < -100) return null;
    let intPart, frac;
    if (n.exp >= 0) {
      const d = n.digits.length <= n.exp + 1 ? n.digits + '0'.repeat(n.exp + 1 - n.digits.length) : n.digits;
      intPart = d.slice(0, n.exp + 1); frac = d.slice(n.exp + 1);
    } else { intPart = '0'; frac = '0'.repeat(-n.exp - 1) + n.digits; }
    return n.sign + intPart.replace(/\B(?=(\d{3})+(?!\d))/g, ',') + (frac ? '.' + frac : '');
  }

  const spec = {
    inputs: [
      { id: 'numbers', label: 'Numbers (one per line)', type: 'textarea', rows: 4, value: '0.000045\n6.022 × 10^23\n299792458', help: 'Type standard form (0.000045 or 1,250.5), E notation (6.022e23) or 6.022 × 10^23.' },
      { id: 'sf', label: 'Significant figures (blank = as typed)', type: 'number', value: '' },
      { id: 'style', label: 'Power of ten written as', type: 'select', value: 'sup', options: [{ value: 'sup', label: '10⁵ (for documents)' }, { value: 'caret', label: '10^5 (plain text)' }] }
    ],
    compute(v) {
      const style = v.style === undefined || v.style === '' ? 'sup' : v.style;
      L.choice({ sup: 1, caret: 1 }, style, 'way to write the power of ten');
      const sfText = v.sf === undefined || v.sf === null ? '' : String(v.sf).trim();
      const sf = sfText === '' ? null : L.num(sfText, 'Significant figures', { integer: true, min: 1, max: 50 });
      const lines = L.lines(v.numbers).map(x => x.trim()).filter(Boolean);
      if (!lines.length) L.fail('Enter at least one number.');
      if (lines.length > 50) L.fail('Enter at most 50 numbers at a time.');
      const rows = lines.map((line, i) => {
        let n;
        try { n = parse(line); } catch (e) { if (e.name === 'InputError' && lines.length > 1) L.fail(`Line ${i + 1}: ${e.message}`); throw e; }
        const r = sf ? toSigFigs(n, sf) : n;
        return { line, n, r };
      });
      const f = rows[0], std = standard(f.r);
      const items = [
        { label: 'Scientific notation', value: scientific(f.r, style) },
        { label: 'E notation', value: eNotation(f.r) },
        { label: 'Standard form', value: std === null ? 'Too long to write out (more than 100 zeros)' : std },
        { label: 'Engineering notation', value: engineering(f.r, style) },
        { label: 'Significant figures', value: f.r.zero ? '—' : String(f.r.digits.length) + (f.n.ambiguous && !sf ? ' (trailing zeros taken as placeholders)' : '') }
      ];
      const notes = ['Rounding is half away from zero, done on the digits themselves.'];
      if (rows.some(x => x.n.ambiguous) && !sf) notes.unshift('A whole number like 1200 is read with its trailing zeros as placeholders (1.2 × 10³). Type 1200. or set significant figures to keep them.');
      return {
        items,
        table: { caption: 'All numbers', columns: ['You typed', 'Scientific', 'Standard form', 'Sig. figs'],
          rows: rows.map(x => { const s = standard(x.r); return [x.line, scientific(x.r, style), s === null ? 'too long' : s, x.r.zero ? '—' : x.r.digits.length]; }) },
        note: notes.join(' ')
      };
    }
  };
  return { meta, spec, parse, toSigFigs, scientific, eNotation, engineering, standard };
});
