(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'find-and-replace', name: 'Find and Replace', tagline: 'Bulk find and replace with regex support',
    features: ['Several find → replace pairs at once', 'Plain text or regular expressions with $1 groups', 'Match case and whole-word options', 'Counts every change'] };
  function escapeRe(s) { return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'); }
  function parsePairs(text) {
    return L.lines(text).map((l, i) => [l, i]).filter(([l]) => l.trim() !== '').map(([l, i]) => {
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
      out = out.replace(re, (...args) => {
        n++;
        if (!o.regex) return rep;
        // args = [match, group1..groupN, offset, input, (namedGroups)]
        const tail = typeof args[args.length - 1] === 'object' && args[args.length - 1] !== null ? 3 : 2;
        const groups = args.slice(1, args.length - tail);
        return rep.replace(/\$(\$|&|\d{1,2})/g, (m, g) => {
          if (g === '$') return '$';
          if (g === '&') return args[0];
          let k = Number(g), rest = '';
          // Like String.replace: "$10" with fewer than 10 groups means group 1 followed by "0".
          if (g.length === 2 && k > groups.length && Number(g[0]) >= 1) { k = Number(g[0]); rest = g[1]; }
          if (k < 1 || k > groups.length) return m; // no such group: keep "$9" as typed, like String.replace
          if (rest) return (groups[k - 1] === undefined ? '' : groups[k - 1]) + rest;
          return groups[k - 1] === undefined ? '' : groups[k - 1];
        });
      });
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
      if (String(v.text === undefined || v.text === null ? '' : v.text) === '') L.fail('Paste the text to change.');
      const pairs = parsePairs(v.pairs);
      if (!pairs.length) L.fail('Add at least one pair like  old => new');
      const r = replaceAll(v.text, pairs, v);
      const total = r.counts.reduce((a, c) => a + c[2], 0);
      const before = L.lines(v.text), after = L.lines(r.text);
      const changedLines = before.length === after.length ? before.filter((l, i) => l !== after[i]).length : null;
      return { items: [{ label: 'Replacements', value: String(total) }, { label: 'Lines changed', value: changedLines === null ? 'line count changed' : String(changedLines) }, { label: 'Characters', value: `${String(v.text).length} → ${r.text.length}` }],
        text: r.text, filename: 'replaced.txt',
        table: { columns: ['Find', 'Replace with', 'Changes'], rows: r.counts } };
    }
  };
  return { meta, spec, replaceAll, parsePairs };
});
