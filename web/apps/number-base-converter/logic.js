(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'number-base-converter', name: 'Number Base Converter', tagline: 'Binary, octal, decimal and hexadecimal conversion',
    features: ['Any base from 2 to 36', 'Exact for very large whole numbers', 'Accepts 0x, 0b and 0o prefixes', 'Negative numbers, with two\'s complement at 8 to 64 bits', 'Shows how the same bits read as signed and unsigned'] };
  const DIGITS = '0123456789abcdefghijklmnopqrstuvwxyz';
  function parse(text, base) {
    let s = String(text || '').trim().toLowerCase().replace(/[\s_]/g, '');
    if (!s) L.fail('Enter a number.');
    if (s.length > 2000) L.fail('Enter at most 2,000 digits.');
    let neg = false;
    if (s[0] === '-' || s[0] === '+') { neg = s[0] === '-'; s = s.slice(1); }
    if (/[.,]/.test(s)) L.fail('Only whole numbers can be converted here (no decimal point or commas).');
    const pre = { '0x': 16, '0b': 2, '0o': 8 }[s.slice(0, 2)];
    if (pre && (base === pre || base === 0)) { base = pre; s = s.slice(2); }
    if (base === 0) base = 10;
    if (!s) L.fail('Enter digits after the prefix.');
    let n = 0n;
    const B = BigInt(base);
    for (const ch of s) {
      const d = DIGITS.indexOf(ch);
      if (d < 0 || d >= base) L.fail(`"${ch}" is not a digit in base ${base}.`);
      n = n * B + BigInt(d);
    }
    return neg ? -n : n;
  }
  function format(n, base) {
    if (n === 0n) return '0';
    const neg = n < 0n;
    let x = neg ? -n : n, out = '';
    const B = BigInt(base);
    while (x > 0n) { out = DIGITS[Number(x % B)] + out; x /= B; }
    return (neg ? '-' : '') + out;
  }
  function group(s, size) {
    const neg = s[0] === '-', body = neg ? s.slice(1) : s;
    const parts = [];
    for (let i = body.length; i > 0; i -= size) parts.unshift(body.slice(Math.max(0, i - size), i));
    return (neg ? '-' : '') + parts.join(' ');
  }
  const FROM = { 0: 0, 2: 2, 8: 8, 10: 10, 16: 16, 36: 36 };
  const WIDTHS = { '': 0, 8: 8, 16: 16, 32: 32, 64: 64 };
  /** Bit pattern of n in w bits: negatives as two's complement, from -2^(w-1) up to the unsigned maximum 2^w - 1. */
  function twos(n, w) {
    const W = BigInt(w), lo = -(1n << (W - 1n)), hi = (1n << W) - 1n;
    if (n < lo || n > hi) L.fail(`${format(n, 10)} does not fit in ${w} bits (range ${format(lo, 10)} to ${format(hi, 10)}).`);
    return n < 0n ? (1n << W) + n : n;
  }
  const spec = {
    inputs: [
      { id: 'value', label: 'Number', value: '255' },
      { id: 'from', label: 'It is written in', type: 'select', value: '0', options: [{ value: '0', label: 'Auto (decimal, or 0x / 0b / 0o prefix)' }, { value: '2', label: 'Binary (2)' }, { value: '8', label: 'Octal (8)' }, { value: '10', label: 'Decimal (10)' }, { value: '16', label: 'Hexadecimal (16)' }, { value: '36', label: 'Base 36' }] },
      { id: 'custom', label: 'Also show base (2-36, optional)', type: 'number', value: '' },
      { id: 'width', label: "Two's complement width", type: 'select', value: '', options: [{ value: '', label: 'Off' }, { value: '8', label: '8 bits' }, { value: '16', label: '16 bits' }, { value: '32', label: '32 bits' }, { value: '64', label: '64 bits' }] }
    ],
    compute(v) {
      const n = parse(v.value, L.choice(FROM, String(v.from === undefined ? '0' : v.from), 'base to read from'));
      const items = [
        { label: 'Decimal', value: group(format(n, 10), 3).replace(/ /g, ','), highlight: true },
        { label: 'Hexadecimal', value: format(n, 16).toUpperCase() },
        { label: 'Binary', value: group(format(n, 2), 4) },
        { label: 'Octal', value: format(n, 8) }
      ];
      if (String(v.custom || '').trim()) {
        const b = L.num(v.custom, 'Base', { integer: true, min: 2, max: 36 });
        items.push({ label: `Base ${b}`, value: format(n, b) });
      }
      const w = L.choice(WIDTHS, String(v.width === undefined ? '' : v.width).trim(), 'width');
      if (w) {
        const tc = twos(n, w), W = BigInt(w);
        // The same bits read both ways: above the signed maximum they mean a negative number.
        const signed = tc >= (1n << (W - 1n)) ? tc - (1n << W) : tc;
        items.push({ label: `${w}-bit two's complement (hex)`, value: format(tc, 16).toUpperCase().padStart(w / 4, '0') },
          { label: `${w}-bit two's complement (binary)`, value: group(format(tc, 2).padStart(w, '0'), 4) },
          { label: `These ${w} bits read as signed / unsigned`, value: `${group(format(signed, 10), 3).replace(/ /g, ',')} / ${group(format(tc, 10), 3).replace(/ /g, ',')}` });
      }
      const bits = n < 0n ? null : format(n, 2).length;
      return { items, note: bits === null ? 'Negative numbers are shown with a minus sign, not as two\'s complement.' : `Needs ${bits} bit${bits === 1 ? '' : 's'} (${Math.ceil(bits / 8) || 1} byte${Math.ceil(bits / 8) > 1 ? 's' : ''}).` };
    }
  };
  return { meta, spec, parse, format, twos };
});
