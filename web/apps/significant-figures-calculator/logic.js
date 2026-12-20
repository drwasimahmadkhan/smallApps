(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'significant-figures-calculator', name: 'Significant Figures Calculator', tagline: 'Round to significant figures',
    features: ['Rounds exactly digit by digit, so 2.675 gives 2.68 (no floating-point surprises)', 'Round half up (school rule) or round half to even', 'Counts the significant figures in what you typed, and flags ambiguous trailing zeros', 'Plain, scientific and E notation, plus a table from 1 to 8 figures'] };

  /** Parse "-0.00450", "1,234.5" or "6.02e23" into sign, significant digit string and decimal point position. */
  function parse(text) {
    const raw = String(text === undefined || text === null ? '' : text).trim();
    if (!raw) L.fail('Enter a number, for example 0.004567 or 6.022e23.');
    let s = raw.replace(/\s*[x×]\s*10\s*\^\s*/i, 'e');
    if (/,/.test(s)) {
      if (!/^[+-]?\d{1,3}(,\d{3})+(\.\d*)?(e[+-]?\d+)?$/i.test(s)) L.fail(`"${raw.slice(0, 30)}" has commas in the wrong places. Use commas only between groups of three digits, or leave them out.`);
      s = s.replace(/,/g, '');
    }
    const m = /^([+-]?)(\d*)(\.(\d*))?(?:e([+-]?\d{1,4}))?$/i.exec(s);
    if (!m || !/\d/.test((m[2] || '') + (m[4] || ''))) L.fail(`"${raw.slice(0, 30)}" is not a number. Use digits with an optional decimal point, like 0.0450 or 1.2e5.`);
    const int = m[2] || '', frac = m[4] || '', hasPoint = !!m[3];
    const all = int + frac;
    if (all.length > 40) L.fail('Use at most 40 digits.');
    const exp = m[5] ? parseInt(m[5], 10) : 0;
    const lead = all.length - all.replace(/^0+/, '').length;
    const digits = all.slice(lead);
    if (Math.abs(exp) > 300) L.fail('The power of ten must be between -300 and 300.');
    return { neg: m[1] === '-', digits, point: int.length + exp - lead, hasPoint, zero: digits === '' };
  }

  /** Significant figures as written: {min, max}; they differ when an integer ends in zeros (1200 could be 2, 3 or 4). */
  function countSig(p) {
    if (p.zero) return null;
    if (p.hasPoint) return { min: p.digits.length, max: p.digits.length };
    const trimmed = p.digits.replace(/0+$/, '');
    // Trailing zeros before the decimal point are ambiguous; zeros after it (from an exponent) are not written.
    const intDigits = Math.max(0, Math.min(p.digits.length, p.point));
    const ambiguous = p.digits.length > trimmed.length && p.digits.length <= intDigits;
    return ambiguous ? { min: trimmed.length, max: p.digits.length } : { min: p.digits.length, max: p.digits.length };
  }

  function roundDigits(p, n, mode) {
    let d = p.digits.padEnd(n, '0');
    let point = p.point;
    const keep = d.slice(0, n), rest = d.slice(n);
    let up = false;
    if (rest.length) {
      const first = rest[0], after = /[1-9]/.test(rest.slice(1));
      if (mode === 'even') up = first > '5' || (first === '5' && (after || Number(keep[n - 1]) % 2 === 1));
      else up = first >= '5';
    }
    let out = keep;
    if (up) {
      const arr = keep.split('').map(Number);
      let i = n - 1;
      while (i >= 0) { if (arr[i] === 9) { arr[i] = 0; i--; } else { arr[i]++; break; } }
      if (i < 0) { arr.unshift(1); point++; arr.pop(); }
      out = arr.join('');
    }
    return { neg: p.neg, digits: out, point };
  }

  function plain(r) {
    const n = r.digits.length;
    let s;
    if (r.point <= 0) s = '0.' + '0'.repeat(-r.point) + r.digits;
    else if (r.point >= n) s = r.digits + '0'.repeat(r.point - n);
    else s = r.digits.slice(0, r.point) + '.' + r.digits.slice(r.point);
    return (r.neg ? '-' : '') + s;
  }
  function scientific(r, sep) {
    const m = r.digits[0] + (r.digits.length > 1 ? '.' + r.digits.slice(1) : '');
    return (r.neg ? '-' : '') + m + (sep === 'e' ? 'e' + (r.point - 1) : ' × 10^' + (r.point - 1));
  }
  /** Plain form is ambiguous when it ends in zeros with no decimal point. */
  const ambiguousPlain = r => r.point >= r.digits.length && /0$/.test(plain(r));

  const spec = {
    inputs: [
      { id: 'number', label: 'Number', type: 'text', value: '0.004567', placeholder: '123.456 or 6.02e23' },
      { id: 'sig', label: 'Significant figures', type: 'number', value: '2' },
      { id: 'mode', label: 'When the dropped part is exactly 5', type: 'select', value: 'up', options: [{ value: 'up', label: 'Round half up, away from zero (school rule)' }, { value: 'even', label: 'Round half to even (banker\'s rounding)' }] }
    ],
    compute(v) {
      const mode = String(v.mode || 'up');
      if (mode !== 'up' && mode !== 'even') L.fail('Choose a rounding rule.');
      const ss = String(v.sig === undefined || v.sig === null ? '' : v.sig).trim();
      if (!/^\d+$/.test(ss)) L.fail('Significant figures must be a whole number from 1 to 20.');
      const n = L.num(ss, 'Significant figures', { min: 1, max: 20, integer: true });
      const p = parse(v.number);
      if (p.zero) {
        return { items: [{ label: 'Rounded', value: '0' }, { label: 'Scientific notation', value: '0' }, { label: 'Significant figures in your number', value: 'Not defined for zero' }],
          note: 'Zero has no significant figures in the usual sense; how many zeros to write after the point depends on the measurement.' };
      }
      const r = roundDigits(p, n, mode);
      const c = countSig(p);
      const items = [
        { label: `Rounded to ${n} significant figure${n > 1 ? 's' : ''}`, value: plain(r) },
        { label: 'Scientific notation', value: scientific(r) },
        { label: 'E notation', value: scientific(r, 'e') },
        { label: 'Significant figures in your number', value: c.min === c.max ? String(c.min) : `${c.min} to ${c.max} (trailing zeros without a decimal point are ambiguous)` }
      ];
      const rows = [];
      for (let k = 1; k <= 8; k++) { const x = roundDigits(p, k, mode); rows.push([k, plain(x), scientific(x)]); }
      return {
        items,
        table: { caption: 'The same number at other precisions', columns: ['Figures', 'Plain', 'Scientific'], rows },
        note: ambiguousPlain(r)
          ? `The plain form ${plain(r)} ends in zeros, so a reader cannot tell how many are significant. Write ${scientific(r)} to show exactly ${n}.`
          : 'Significant figures start at the first non-zero digit. Zeros at the end count when there is a decimal point.'
      };
    }
  };
  return { meta, spec, parse, countSig, roundDigits, plain, scientific };
});
