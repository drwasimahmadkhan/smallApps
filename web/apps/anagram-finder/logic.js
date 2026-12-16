(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'anagram-finder',
    name: 'Anagram Finder',
    tagline: 'Check if two words are anagrams',
    features: ['Checks one word or phrase against one or many others (one per line)',
      'Shows exactly which letters are missing or left over when they are not anagrams',
      'Can ignore spaces, punctuation and accents, so "Dormitory" matches "Dirty room"', 'Works with any alphabet, Urdu included']
  };
  const MAX_LINES = 1000, MAX_LEN = 1000;

  function key(s, o) {
    let t = String(s).normalize('NFC').toLowerCase();
    if (o.ignoreAccents) t = t.normalize('NFD').replace(/\p{M}/gu, '').normalize('NFC');
    if (o.ignoreSpaces) t = t.replace(/[^\p{L}\p{M}\p{N}]/gu, '');
    return Array.from(t);
  }
  function counts(chars) { const m = new Map(); for (const c of chars) m.set(c, (m.get(c) || 0) + 1); return m; }
  function spell(m) { return [...m].sort((a, b) => a[0].localeCompare(b[0])).map(([c, n]) => (c === ' ' ? '(space)' : c) + (n > 1 ? ' ×' + n : '')).join(', '); }

  /** Compare two words: which letters the second is missing and which it has left over. */
  function compare(a, b, o) {
    const opts = Object.assign({ ignoreSpaces: true, ignoreAccents: false }, o);
    const ka = key(a, opts), kb = key(b, opts);
    const ca = counts(ka), cb = counts(kb);
    const missing = new Map(), extra = new Map();
    for (const [c, n] of ca) if (n > (cb.get(c) || 0)) missing.set(c, n - (cb.get(c) || 0));
    for (const [c, n] of cb) if (n > (ca.get(c) || 0)) extra.set(c, n - (ca.get(c) || 0));
    const anagram = ka.length > 0 && !missing.size && !extra.size;
    return { anagram, same: anagram && ka.join('') === kb.join(''), missing: spell(missing), extra: spell(extra), letters: ka.length, sorted: ka.slice().sort().join('') };
  }

  const spec = {
    inputs: [
      { id: 'word', label: 'Word or phrase', type: 'text', value: 'Listen', wide: true },
      { id: 'others', label: 'Check against (one per line)', type: 'textarea', value: 'Silent\nEnlist\nTinsel\nListens', wide: true },
      { id: 'ignoreSpaces', label: 'Ignore spaces and punctuation', type: 'checkbox', value: true },
      { id: 'ignoreAccents', label: 'Ignore accents and marks (é = e)', type: 'checkbox', value: false }
    ],
    compute(v) {
      const word = String(v.word === undefined || v.word === null ? '' : v.word).trim();
      if (!word) L.fail('Type the first word or phrase.');
      if (word.length > MAX_LEN) L.fail('Keep the first word under 1,000 characters.');
      const others = String(v.others === undefined || v.others === null ? '' : v.others).split(/\r?\n/).map(s => s.trim()).filter(Boolean);
      if (!others.length) L.fail('Type at least one word to check against.');
      if (others.length > MAX_LINES) L.fail('Check at most 1,000 words at a time.');
      if (others.some(o => o.length > MAX_LEN)) L.fail('Keep each word under 1,000 characters.');
      const o = { ignoreSpaces: !!v.ignoreSpaces, ignoreAccents: !!v.ignoreAccents };
      if (!key(word, o).length) L.fail('The first word has no letters to compare.');
      const res = others.map(w => ({ w, r: compare(word, w, o) }));
      const yes = res.filter(x => x.r.anagram && !x.r.same);
      const verdict = r => r.same ? 'Same word' : r.anagram ? 'Yes' : 'No';
      const first = res[0].r, self = compare(word, word, o);
      return {
        items: [
          { label: others.length > 1 ? `Is "${others[0].slice(0, 40)}" an anagram?` : 'Anagram?', value: first.same ? 'Same word, same letter order' : first.anagram ? 'Yes, same letters' : 'No' },
          { label: 'Anagrams found', value: `${yes.length} of ${others.length}` },
          { label: 'Letters compared', value: String(self.letters) },
          { label: 'Letters in order', value: self.sorted }
        ],
        table: { columns: ['Word', 'Anagram?', 'Missing letters', 'Extra letters'], rows: res.map(x => [x.w, verdict(x.r), x.r.missing || '—', x.r.extra || '—']) },
        text: yes.length ? yes.map(x => x.w).join('\n') : 'No anagrams in the list.', filename: 'anagrams.txt'
      };
    }
  };
  return { meta, spec, compare };
});
