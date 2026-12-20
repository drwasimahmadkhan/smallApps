(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'random-pin-generator', name: 'Random PIN Generator', tagline: 'Random PINs without patterns',
    features: ['Random 4 to 12 digit PINs from the browser\'s secure random numbers', 'Skips easy-to-guess patterns: one digit repeated, runs like 1234 or 9876, repeats like 1212, pairs like 1122, years and dates, and the most used PINs',
      'Shows how many PINs are left after the rules and the strength in bits', 'Check a PIN you already use to see which patterns it falls into'] };

  // The 20 most used 4-digit PINs in the DataGenetics study of 3.4 million PINs, plus keypad lines 2580 and 0852,
  // and well-known 6-digit choices.
  const COMMON = new Set(['1234', '1111', '0000', '1212', '7777', '1004', '2000', '4444', '2222', '6969', '9999', '3333', '5555', '6666',
    '1122', '1313', '8888', '4321', '2001', '1010', '2580', '0852',
    '123456', '654321', '111111', '000000', '123123', '121212', '112233', '666666', '696969', '101010', '102030', '123321', '159753', '147258', '258369', '789456', '987654']);
  const RULES = {
    same: 'Same digit throughout (0000)',
    run: 'Straight run up or down (1234, 9876, 7890)',
    repeat: 'Repeats a shorter block (1212, 123123)',
    pairs: 'Doubled digits (1122, 445566)',
    date: 'Looks like a year or a date (1987, 2512, 140899)',
    common: 'One of the most used PINs (2580, 1004, 123456)'
  };
  const ORDER = Object.keys(RULES);

  const DIM = [31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
  const validDM = (d, m) => m >= 1 && m <= 12 && d >= 1 && d <= DIM[m - 1];
  const two = (s, i) => Number(s.slice(i, i + 2));
  const yearOk = y => y >= 1900 && y <= 2099;

  function looksLikeDate(p) {
    if (p.length === 4) return yearOk(Number(p)) || validDM(two(p, 0), two(p, 2)) || validDM(two(p, 2), two(p, 0));
    if (p.length === 6) return validDM(two(p, 0), two(p, 2)) || validDM(two(p, 2), two(p, 0)) || validDM(two(p, 4), two(p, 2));
    if (p.length === 8) {
      return (yearOk(Number(p.slice(4))) && (validDM(two(p, 0), two(p, 2)) || validDM(two(p, 2), two(p, 0))))
        || (yearOk(Number(p.slice(0, 4))) && validDM(two(p, 6), two(p, 4)));
    }
    return false;
  }

  /** Names of the rules a PIN breaks. */
  function patterns(p) {
    const d = p.split('').map(Number), n = d.length, out = [];
    if (d.every(x => x === d[0])) out.push('same');
    let up = true, down = true;
    for (let i = 1; i < n; i++) { if (d[i] !== (d[i - 1] + 1) % 10) up = false; if (d[i] !== (d[i - 1] + 9) % 10) down = false; }
    if (up || down) out.push('run');
    for (let b = 1; b <= n / 2; b++) if (n % b === 0 && p === p.slice(0, b).repeat(n / b)) { out.push('repeat'); break; }
    if (n % 2 === 0 && d.every((x, i) => i % 2 === 1 || x === d[i + 1])) out.push('pairs');
    if (looksLikeDate(p)) out.push('date');
    if (COMMON.has(p)) out.push('common');
    return out;
  }

  const blocked = (p, on) => patterns(p).some(r => on[r]);

  /** How many PINs of this length pass the rules: counted exactly up to 6 digits, estimated from a sample above that. */
  const counted = new Map();
  function allowedCount(len, on) {
    const key = len + ':' + ORDER.map(k => (on[k] ? 1 : 0)).join('');
    if (!counted.has(key)) counted.set(key, countAllowed(len, on));
    return counted.get(key);
  }
  function countAllowed(len, on) {
    const total = Math.pow(10, len);
    if (len <= 6) {
      let bad = 0;
      for (let i = 0; i < total; i++) if (blocked(String(i).padStart(len, '0'), on)) bad++;
      return { allowed: total - bad, exact: true };
    }
    const rand = L.rng(1);
    let bad = 0;
    const N = 50000;
    for (let i = 0; i < N; i++) { let s = ''; for (let k = 0; k < len; k++) s += Math.floor(rand() * 10); if (blocked(s, on)) bad++; }
    return { allowed: total * (1 - bad / N), exact: false };
  }

  function generate(len, count, on, rand) {
    const out = new Set();
    let tries = 0;
    while (out.size < count) {
      if (++tries > count * 1000) L.fail('Could not find enough PINs that pass every rule: ask for fewer or untick a rule.');
      let s = '';
      for (let k = 0; k < len; k++) s += Math.min(9, Math.floor(rand() * 10));
      if (!blocked(s, on) && !out.has(s)) out.add(s);
    }
    return [...out];
  }

  const spec = {
    button: 'Generate',
    inputs: [
      { id: 'length', label: 'Digits per PIN', type: 'number', value: '4' },
      { id: 'count', label: 'How many PINs', type: 'number', value: '5' },
      ...ORDER.map(k => ({ id: 'no_' + k, label: 'Skip: ' + RULES[k], type: 'checkbox', value: true })),
      { id: 'check', label: 'Check a PIN you use (optional, stays on this device)', type: 'text', value: '' }
    ],
    compute(v, seed) {
      const len = L.num(v.length, 'digits per PIN', { integer: true, min: 4, max: 12 });
      const count = L.num(v.count, 'how many PINs', { integer: true, min: 1, max: 100 });
      const on = {};
      ORDER.forEach(k => { on[k] = v['no_' + k] === undefined ? true : !!v['no_' + k]; });
      const { allowed, exact } = allowedCount(len, on);
      if (allowed < count) L.fail(`Only ${allowed} PINs of ${len} digits pass these rules: ask for fewer.`);
      const pins = generate(len, count, on, L.rng(seed));
      const total = Math.pow(10, len);
      const items = [
        { label: 'Your PIN', value: pins[0] },
        { label: 'PINs that pass the rules', value: `${exact ? '' : 'about '}${L.fmt(allowed, 0)} of ${L.fmt(total, 0)} (${L.fmt((1 - allowed / total) * 100, 2)}% skipped)` },
        { label: 'Strength', value: `${L.fmt(Math.log2(allowed), 1)} bits (a lucky first guess: 1 in ${L.fmt(allowed, 0)})` }
      ];
      const c = String(v.check === undefined || v.check === null ? '' : v.check).replace(/\s+/g, '');
      if (c) {
        if (!/^\d{4,12}$/.test(c)) L.fail('The PIN to check must be 4 to 12 digits, with no letters or symbols.');
        const hit = patterns(c);
        items.push({ label: 'Your PIN check', value: hit.length ? 'Easy to guess: ' + hit.map(r => RULES[r].replace(/ \(.*\)$/, '').toLowerCase()).join('; ') : 'No common pattern found', highlight: hit.length > 0 });
      }
      return {
        items,
        text: pins.join('\n'),
        table: { caption: 'PINs', columns: ['#', 'PIN'], rows: pins.map((p, i) => [String(i + 1), p]) },
        note: 'Most phones and cards lock after 3 to 10 wrong tries, so even a 4-digit PIN is safe if it is not a pattern people try first. Never use your birthday, CNIC or phone digits. Generated on your device; nothing is sent anywhere.'
      };
    }
  };
  return { meta, spec, patterns, allowedCount, generate, RULES };
});
