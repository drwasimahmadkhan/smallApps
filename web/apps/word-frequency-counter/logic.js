(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'word-frequency-counter',
    name: 'Word Frequency Counter',
    tagline: 'Rank words by how often they appear',
    features: ['Full ranked list of every word with count, share and running total', 'Ignore common English words, short words, numbers or your own list',
      'Case-sensitive or not', 'Words used once and vocabulary variety; works with Urdu and other scripts']
  };

  const STOP = new Set(('a an the and or but if of to in on at by for with from as is are was were be been being it its this that these those ' +
    'i you he she we they them his her our your their my me us not no so than then there here what which who whom when where why how all any ' +
    'both each few more most other some such only own same too very can will just do does did has have had into over under about after before ' +
    'up down out off again further once also may might must shall should would could').split(' '));

  // Letters, digits and marks (vowel signs, aerab), with inner apostrophes: don't, O'Brien.
  function tokens(text) {
    return String(text).replace(/[’‘]/g, "'").match(/[\p{L}\p{N}\p{M}]+(?:'[\p{L}\p{M}]+)*/gu) || [];
  }

  function count(text, o) {
    const ignore = new Set(String(o.ignore || '').split(/[,\n]/).map(w => w.trim()).filter(Boolean).map(w => o.matchCase ? w : w.toLowerCase()));
    const counts = new Map();
    let total = 0;
    for (const raw of tokens(text)) {
      const w = o.matchCase ? raw : raw.toLowerCase();
      if (o.skipNumbers && /^[\p{N}]+$/u.test(w)) continue;
      if ([...w].length < o.minLen) continue;
      if (o.skipCommon && STOP.has(w.toLowerCase())) continue;
      if (ignore.has(w)) continue;
      counts.set(w, (counts.get(w) || 0) + 1);
      total++;
    }
    const list = [...counts.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
    // Standard competition ranking: 1, 2, 2, 4.
    let rank = 0;
    const ranked = list.map(([word, n], i) => { if (i === 0 || n !== list[i - 1][1]) rank = i + 1; return { rank, word, n }; });
    return { ranked, total };
  }

  const spec = {
    inputs: [
      { id: 'text', label: 'Text', type: 'textarea', value: 'The cat and the hat. And THE bat!', wide: true },
      { id: 'skipCommon', label: 'Ignore common English words (the, and, of…)', type: 'checkbox', value: false },
      { id: 'skipNumbers', label: 'Ignore numbers', type: 'checkbox', value: true },
      { id: 'matchCase', label: 'Case-sensitive (The and the counted apart)', type: 'checkbox', value: false },
      { id: 'minLen', label: 'Shortest word to count (letters)', type: 'number', value: '1' },
      { id: 'ignore', label: 'Also ignore these words (comma separated)', type: 'text', value: '' },
      { id: 'top', label: 'Show', type: 'select', value: '100', options: [{ value: '25', label: 'Top 25' }, { value: '100', label: 'Top 100' }, { value: 'all', label: 'All words' }] }
    ],
    compute(v) {
      const text = String(v.text === undefined ? '' : v.text);
      if (!text.trim()) L.fail('Paste some text to count.');
      if (text.length > 5000000) L.fail('The text is too long (over 5 million characters).');
      const minLen = L.num(v.minLen === '' || v.minLen === undefined ? '1' : v.minLen, 'Shortest word', { integer: true, min: 1, max: 50 });
      if (!['25', '100', 'all'].includes(String(v.top))) L.fail('Choose how many words to show.');
      const r = count(text, { skipCommon: !!v.skipCommon, skipNumbers: !!v.skipNumbers, matchCase: !!v.matchCase, minLen, ignore: v.ignore });
      if (!r.total) L.fail('No words left to count. Loosen the filters or add more text.');
      const once = r.ranked.filter(x => x.n === 1).length;
      const top = r.ranked[0];
      const tied = r.ranked.filter(x => x.n === top.n).map(x => x.word);
      const shown = v.top === 'all' ? r.ranked : r.ranked.slice(0, Number(v.top));
      let cum = 0;
      const rows = r.ranked.map(x => { cum += x.n; return [x.rank, x.word, x.n, L.fmt(x.n * 100 / r.total, 2) + '%', L.fmt(cum * 100 / r.total, 1) + '%']; }).slice(0, shown.length);
      return {
        items: [
          { label: 'Most frequent', value: `${tied.slice(0, 5).join(', ')}${tied.length > 5 ? ' …' : ''} (${top.n} time${top.n > 1 ? 's' : ''})` },
          { label: 'Words counted', value: L.fmt(r.total, 0) },
          { label: 'Different words', value: L.fmt(r.ranked.length, 0) },
          { label: 'Words used only once', value: L.fmt(once, 0) },
          { label: 'Vocabulary variety (different ÷ counted)', value: L.fmt(r.ranked.length * 100 / r.total, 1) + '%' }
        ],
        table: { caption: `${shown.length === r.ranked.length ? 'All' : 'Top ' + shown.length + ' of ' + r.ranked.length} words; shares are of the words counted`,
          columns: ['Rank', 'Word', 'Count', 'Share', 'Running total'], rows, limit: 5000 }
      };
    }
  };
  return { meta, spec, tokens, count };
});
