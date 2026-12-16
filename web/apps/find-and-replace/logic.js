(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'find-and-replace', name: 'Find and Replace', tagline: 'Bulk find and replace with regex support',
    features: ['Several find → replace pairs at once', 'Plain text or regular expressions with $1 groups', 'Match case and whole-word options', 'Counts every change'] };
  function escapeRe(s) { return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'); }
  function parsePairs(text) {
    return L.lines(text).filter(l => l.trim() !== '').map((l, i) => {
      const k = l.indexOf('=>');
      if (k < 0) L.fail(`Line ${i + 1}: write each pair as  find => replace`);
      return [l.slice(0, k).replace(/^ /, '').replace(/ $/, ''), l.slice(k + 2).replace(/^ /, '').replace(/ $/, '')];
    });
  }
  function replaceAll(text, pairs, o) {
    let out = String(text);
    const counts = [];
    for (const [find, rep] of pairs) {
      if (!find) L.fail('A find text is empty.');
      let src = o.regex ? find : escapeRe(find);
      if (o.whole) src = '(?<![\\p{L}\\p{N}_])(?:' + src + ')(?![\\p{L}\\p{N}_])';
      let re;
      try { re = new RegExp(src, 'gu' + (o.matchCase ? '' : 'i') + (o.regex ? 'm' : '')); } catch (e) { L.fail(`"${find}" is not a valid regular expression: ${e.message}`); }
      let n = 0;
      out = out.replace(re, (...args) => { n++; if (!o.regex) return rep; return rep.replace(/\$(\d+|&)/g, (m, g) => g === '&' ? args[0] : (args[Number(g)] === undefined || typeof args[Number(g)] !== 'string' ? '' : args[Number(g)])); });
      counts.push([find, rep, n]);
    }
    return { text: out, counts };
  }
  const spec = {
    inputs: [
      { id: 'text', label: 'Text', type: 'textarea', value: 'Dear Customer,\nYour order ORD-1042 ships today. Order ORD-1043 ships tomorrow.' },
      { id: 'pairs', label: 'Find => Replace (one pair per line)', type: 'textarea', value: 'Customer => Ayesha\nORD-(\\d+) => #$1' },
      { id: 'regex', label: 'Use regular expressions', type: 'checkbox', value: true },
      { id: 'matchCase', label: 'Match case', type: 'checkbox', value: true },
      { id: 'whole', label: 'Whole words only', type: 'checkbox', value: false }
    ],
    compute(v) {
      const r = replaceAll(v.text, parsePairs(v.pairs), v);
      const total = r.counts.reduce((a, c) => a + c[2], 0);
      return { items: [{ label: 'Replacements', value: String(total) }], text: r.text, filename: 'replaced.txt',
        table: { columns: ['Find', 'Replace with', 'Changes'], rows: r.counts } };
    }
  };
  return { meta, spec, replaceAll, parsePairs };
});
