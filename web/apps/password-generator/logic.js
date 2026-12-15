(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'password-generator', name: 'Password Generator', tagline: 'Strong random passwords with options',
    features: ['Cryptographically secure randomness', 'Choose length and character sets', 'Avoid look-alike characters (0/O, 1/l)', 'Every chosen set is always included', 'Shows strength in bits'] };
  const SETS = { lower: 'abcdefghijklmnopqrstuvwxyz', upper: 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', digits: '0123456789', symbols: '!@#$%^&*()-_=+[]{};:,.?/' };
  const SIMILAR = /[0O1lI|]/g;
  function pickIndex(n, rand) { return Math.floor(rand() * n); }
  function generate(length, opts, rand) {
    const sets = Object.keys(SETS).filter(k => opts[k]).map(k => opts.noSimilar ? SETS[k].replace(SIMILAR, '') : SETS[k]);
    if (!sets.length) L.fail('Choose at least one type of character.');
    if (length < sets.length) L.fail(`Length must be at least ${sets.length} to include every chosen type.`);
    const all = sets.join('');
    const chars = sets.map(s => s[pickIndex(s.length, rand)]);
    while (chars.length < length) chars.push(all[pickIndex(all.length, rand)]);
    return L.shuffle(chars, rand).join('');
  }
  function bits(length, opts) {
    const n = Object.keys(SETS).filter(k => opts[k]).map(k => opts.noSimilar ? SETS[k].replace(SIMILAR, '') : SETS[k]).join('').length;
    return n ? length * Math.log2(n) : 0;
  }
  function strength(b) { return b < 40 ? 'Weak' : b < 60 ? 'Fair' : b < 80 ? 'Strong' : 'Very strong'; }
  const spec = {
    button: 'Generate',
    inputs: [
      { id: 'length', label: 'Length', type: 'number', value: '16' },
      { id: 'count', label: 'How many passwords', type: 'number', value: '5' },
      { id: 'lower', label: 'Lower case (a-z)', type: 'checkbox', value: true },
      { id: 'upper', label: 'Upper case (A-Z)', type: 'checkbox', value: true },
      { id: 'digits', label: 'Numbers (0-9)', type: 'checkbox', value: true },
      { id: 'symbols', label: 'Symbols (!@#...)', type: 'checkbox', value: true },
      { id: 'noSimilar', label: 'Avoid look-alike characters', type: 'checkbox', value: true }
    ],
    compute(v) {
      const len = L.num(v.length, 'Length', { integer: true, min: 4, max: 256 });
      const n = L.num(v.count, 'How many', { integer: true, min: 1, max: 100 });
      const rand = L.rng();
      const list = Array.from({ length: n }, () => generate(len, v, rand));
      const b = bits(len, v);
      return { items: [{ label: 'Strength', value: strength(b) + ' (' + Math.round(b) + ' bits)' }], text: list.join('\n'), filename: 'passwords.txt',
        note: 'Generated on your device and never sent anywhere. Use a different password for every account.' };
    }
  };
  return { meta, spec, generate, bits, strength };
});
