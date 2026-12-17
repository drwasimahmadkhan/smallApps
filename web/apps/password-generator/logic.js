(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'password-generator', name: 'Password Generator', tagline: 'Strong random passwords with options',
    features: ['Cryptographically secure randomness', 'Choose length and character sets', 'Avoid look-alike characters (0/O, 1/l)', 'Every chosen set is always included', 'Shows strength in bits'] };
  const SETS = { lower: 'abcdefghijklmnopqrstuvwxyz', upper: 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', digits: '0123456789', symbols: '!@#$%^&*()-_=+[]{};:,.?/' };
  const SIMILAR = /[0O1lI|]/g;
  const NAMES = { lower: 'lower case letters', upper: 'upper case letters', digits: 'numbers', symbols: 'symbols' };
  /** Unbiased index 0 .. n-1: rand() gives multiples of 2^-32, so values past the last whole multiple of n are drawn again. */
  function pickIndex(n, rand) {
    const limit = Math.floor(4294967296 / n) * n;
    for (;;) { const x = Math.floor(rand() * 4294967296); if (x < limit) return x % n; }
  }
  /** The chosen character sets after removing look-alikes and any excluded characters. */
  function pools(opts) {
    const ex = String(opts.exclude || '');
    return Object.keys(SETS).filter(k => opts[k]).map(k => {
      const set = (opts.noSimilar ? SETS[k].replace(SIMILAR, '') : SETS[k]).split('').filter(c => !ex.includes(c)).join('');
      if (!set) L.fail('Every one of the ' + NAMES[k] + ' is excluded; untick it or exclude fewer characters.');
      return set;
    });
  }
  function generate(length, opts, rand) {
    const sets = pools(opts);
    if (!sets.length) L.fail('Choose at least one type of character.');
    if (length < sets.length) L.fail(`Length must be at least ${sets.length} to include every chosen type.`);
    const all = sets.join('');
    const chars = sets.map(s => s[pickIndex(s.length, rand)]);
    while (chars.length < length) chars.push(all[pickIndex(all.length, rand)]);
    for (let i = chars.length - 1; i > 0; i--) { const j = pickIndex(i + 1, rand); const t = chars[i]; chars[i] = chars[j]; chars[j] = t; }
    return chars.join('');
  }
  /** Upper bound on strength: length x log2(pool size). */
  function bits(length, opts) {
    const n = pools(opts).join('').length;
    return n ? length * Math.log2(n) : 0;
  }
  function strength(b) { return b < 40 ? 'Weak' : b < 60 ? 'Fair' : b < 80 ? 'Strong' : 'Very strong'; }
  /** Average time to guess at 10 billion guesses a second (half the space). */
  function crackTime(b) {
    const sec = Math.pow(2, b - 1) / 1e10;
    if (sec < 1) return 'Under a second';
    const units = [[1, 'seconds', 60], [60, 'minutes', 3600], [3600, 'hours', 86400], [86400, 'days', 31556952]];
    for (const [size, name, limit] of units) if (sec < limit) return L.fmtSmart(sec / size, 0) + ' ' + name;
    const years = sec / 31556952;
    if (years < 1e6) return L.fmtSmart(years, 0) + ' years';
    return 'More than 10^' + Math.floor(Math.log10(years)) + ' years';
  }
  const spec = {
    button: 'Generate',
    inputs: [
      { id: 'length', label: 'Length', type: 'number', value: '16' },
      { id: 'count', label: 'How many passwords', type: 'number', value: '5' },
      { id: 'lower', label: 'Lower case (a-z)', type: 'checkbox', value: true },
      { id: 'upper', label: 'Upper case (A-Z)', type: 'checkbox', value: true },
      { id: 'digits', label: 'Numbers (0-9)', type: 'checkbox', value: true },
      { id: 'symbols', label: 'Symbols (!@#...)', type: 'checkbox', value: true },
      { id: 'noSimilar', label: 'Avoid look-alike characters', type: 'checkbox', value: true },
      { id: 'exclude', label: 'Characters to leave out (optional, e.g. symbols a site refuses)', type: 'text', value: '' }
    ],
    compute(v) {
      const len = L.num(v.length, 'Length', { integer: true, min: 4, max: 256 });
      const n = L.num(v.count, 'How many', { integer: true, min: 1, max: 100 });
      if (String(v.exclude || '').length > 200) L.fail('Enter at most 200 characters to leave out.');
      const rand = L.rng();
      const list = Array.from({ length: n }, () => generate(len, v, rand));
      const b = bits(len, v);
      return { items: [{ label: 'Strength', value: strength(b) + ' (' + Math.round(b) + ' bits)' },
        { label: 'Characters to choose from', value: String(pools(v).join('').length) },
        { label: 'Average time to guess at 10 billion tries a second', value: crackTime(b) }],
        text: list.join('\n'), filename: 'passwords.txt',
        note: 'Generated on your device with secure randomness and never sent anywhere. Use a different password for every account.' };
    }
  };
  return { meta, spec, generate, bits, strength, crackTime, pools, pickIndex };
});
