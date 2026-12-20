(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'palindrome-checker',
    name: 'Palindrome Checker',
    tagline: 'Check words and sentences for palindromes',
    features: ['Checks every line: words, numbers and whole sentences',
      'Letters only (ignores spaces, punctuation and case), every character exactly, or word by word',
      'Shows where a line first stops mirroring', 'Finds the longest palindrome hidden inside each line']
  };
  const MODES = ['letters', 'strict', 'words'];
  const MAX_LINES = 1000, MAX_LINE = 5000;

  /** The units compared from both ends: letters/digits, every character, or whole words. */
  function units(line, mode, ignoreAccents) {
    let s = String(line).normalize('NFC');
    if (ignoreAccents) s = s.normalize('NFD').replace(/\p{M}/gu, '').normalize('NFC');
    if (mode === 'strict') return Array.from(s);
    if (mode === 'words') return (s.toLowerCase().match(/[\p{L}\p{M}\p{N}]+(?:['’][\p{L}\p{M}]+)*/gu) || []);
    return Array.from(s.toLowerCase().replace(/[^\p{L}\p{M}\p{N}]/gu, ''));
  }

  /** Longest run that reads the same both ways (Manacher's algorithm, linear time). */
  function longest(u) {
    const SEP = Symbol('sep');
    const t = [SEP];
    for (const x of u) t.push(x, SEP);
    const p = new Array(t.length).fill(0);
    let c = 0, r = 0, bestLen = 0, bestStart = 0;
    for (let i = 0; i < t.length; i++) {
      if (i < r) p[i] = Math.min(r - i, p[2 * c - i]);
      while (i - p[i] - 1 >= 0 && i + p[i] + 1 < t.length && t[i - p[i] - 1] === t[i + p[i] + 1]) p[i]++;
      if (i + p[i] > r) { c = i; r = i + p[i]; }
      if (p[i] > bestLen) { bestLen = p[i]; bestStart = (i - p[i]) / 2; }
    }
    return u.slice(bestStart, bestStart + bestLen);
  }

  function check(line, mode, o) {
    const opts = o || {};
    const u = units(line, mode || 'letters', !!opts.ignoreAccents);
    if (!u.length) return { empty: true, palindrome: false, compared: '', mismatch: '', longest: '' };
    let mismatch = '';
    for (let i = 0, j = u.length - 1; i < j; i++, j--) {
      if (u[i] !== u[j]) { mismatch = `"${u[i]}" (position ${i + 1}) vs "${u[j]}" (position ${j + 1})`; break; }
    }
    const sep = mode === 'words' ? ' ' : '';
    return { empty: false, palindrome: !mismatch, compared: u.join(sep), mismatch, longest: longest(u).join(sep), count: u.length };
  }

  const MODE_LABEL = { letters: 'Letters and digits only (ignore spaces, punctuation, case)', strict: 'Every character exactly', words: 'Word by word' };

  const spec = {
    inputs: [
      { id: 'text', label: 'Words or sentences (one per line)', type: 'textarea', value: 'Racecar\nA man, a plan, a canal: Panama\nNever odd or even\nHello world\n12321', wide: true },
      { id: 'mode', label: 'Compare', type: 'select', value: 'letters', options: MODES.map(m => ({ value: m, label: MODE_LABEL[m] })) },
      { id: 'ignoreAccents', label: 'Ignore accents and marks (é = e)', type: 'checkbox', value: true }
    ],
    compute(v) {
      if (!MODES.includes(v.mode)) L.fail('Choose how to compare.');
      const lines = String(v.text === undefined || v.text === null ? '' : v.text).split(/\r?\n/).map(s => s.trim()).filter(Boolean);
      if (!lines.length) L.fail('Type a word or sentence to check.');
      if (lines.length > MAX_LINES) L.fail('Check at most 1,000 lines at a time.');
      lines.forEach((l, i) => { if (l.length > MAX_LINE) L.fail(`Line ${i + 1} is too long (over 5,000 characters).`); });
      const res = lines.map(l => ({ l, r: check(l, v.mode, { ignoreAccents: !!v.ignoreAccents }) }));
      const yes = res.filter(x => x.r.palindrome);
      const f = res[0].r;
      const unit = v.mode === 'words' ? 'Words' : v.mode === 'strict' ? 'Characters' : 'Letters and digits';
      return {
        items: [
          { label: lines.length > 1 ? `"${lines[0].slice(0, 40)}"` : 'Palindrome?', value: f.empty ? 'Nothing to compare' : f.palindrome ? 'Yes, a palindrome' : 'No' },
          { label: 'Palindromes', value: `${yes.length} of ${lines.length} line${lines.length === 1 ? '' : 's'}` },
          { label: 'First difference', value: f.empty ? '—' : f.mismatch || 'none, it mirrors all the way' },
          { label: `${unit} compared`, value: String(f.empty ? 0 : f.count) },
          { label: 'Longest palindrome inside', value: f.longest || '—' }
        ],
        table: { columns: ['Line', 'Palindrome?', 'Compared as', 'First difference', 'Longest palindrome inside'],
          rows: res.map(x => [x.l, x.r.empty ? 'Nothing to compare' : x.r.palindrome ? 'Yes' : 'No', x.r.compared || '—', x.r.mismatch || '—', x.r.longest || '—']) }
      };
    }
  };
  return { meta, spec, check, longest };
});
