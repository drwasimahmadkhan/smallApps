(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'keyword-density-checker', name: 'Keyword Density Checker', tagline: 'Most used words and phrases in an article',
    features: ['Top words, 2-word and 3-word phrases', 'Skips common filler words (English)', 'Checks a target keyword', 'Works with Urdu and other scripts'] };
  const STOP = new Set('a an the and or but if of to in on at by for with from as is are was were be been being it its this that these those i you he she we they them his her our your their my me us not no so than then there here what which who whom when where why how all any both each few more most other some such only own same too very can will just do does did has have had into over under about after before up down out off again further once also may might must shall should would could'.split(' '));
  // \p{M} keeps vowel signs and diacritics inside words (Hindi, Urdu with aerab, accents typed as combining marks).
  function tokens(text) { return (String(text).toLowerCase().match(/[\p{L}\p{N}\p{M}]+(?:['’][\p{L}\p{M}]+)*/gu) || []); }
  function ngrams(tok, n, skipStop) {
    const counts = new Map();
    for (let i = 0; i + n <= tok.length; i++) {
      const g = tok.slice(i, i + n);
      if (skipStop && (STOP.has(g[0]) || STOP.has(g[n - 1]))) continue;
      if (n === 1 && /^\d+$/.test(g[0])) continue;
      const k = g.join(' ');
      counts.set(k, (counts.get(k) || 0) + 1);
    }
    return [...counts.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
  }
  function countPhrase(tok, phrase) {
    const p = tokens(phrase);
    if (!p.length) return 0;
    let n = 0;
    for (let i = 0; i + p.length <= tok.length; i++) if (p.every((w, j) => tok[i + j] === w)) n++;
    return n;
  }
  const spec = {
    inputs: [
      { id: 'text', label: 'Article text', type: 'textarea', value: 'Solar panels cut electricity bills. Good solar panels last 25 years, and solar panels need little care. Net metering lets you sell extra power.' },
      { id: 'keyword', label: 'Target keyword (optional)', value: 'solar panels' },
      { id: 'size', label: 'Show', type: 'select', value: '1', options: [{ value: '1', label: 'Single words' }, { value: '2', label: '2-word phrases' }, { value: '3', label: '3-word phrases' }] },
      { id: 'stop', label: 'Skip common filler words', type: 'checkbox', value: true }
    ],
    compute(v) {
      const tok = tokens(v.text);
      if (tok.length < 5) L.fail('Paste at least a few sentences.');
      const n = Number(v.size === undefined ? 1 : v.size);
      if (![1, 2, 3].includes(n)) L.fail('Choose single words, 2-word or 3-word phrases.');
      if (tok.length > 1000000) L.fail('The text is too long (over 1,000,000 words).');
      const top = ngrams(tok, n, v.stop).slice(0, 25);
      const items = [{ label: 'Total words', value: String(tok.length) }, { label: 'Unique words', value: String(new Set(tok).size) }];
      let note = '';
      if (String(v.keyword || '').trim()) {
        const c = countPhrase(tok, v.keyword), words = tokens(v.keyword).length;
        const dens = c * words * 100 / tok.length;
        items.unshift({ label: `"${v.keyword.trim()}"`, value: `${c} times · ${L.fmt(dens, 1)}%`, highlight: true });
        note = dens > 3 ? 'Above about 3% can read as keyword stuffing. Use natural variations.' : c === 0 ? 'The keyword does not appear in the text.' : '';
      }
      return { items, table: { columns: [n === 1 ? 'Word' : 'Phrase', 'Count', 'Density'], rows: top.map(([k, c]) => [k, c, L.fmt(c * n * 100 / tok.length, 1) + '%']) }, note };
    }
  };
  return { meta, spec, tokens, ngrams, countPhrase };
});
