(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'sort-lines', name: 'Sort Lines', tagline: 'Sort text lines alphabetically, numerically or by length',
    features: ['A to Z with natural number order (item2 before item10)', 'Numeric, by length, reverse, shuffle', 'Optional removal of duplicates and blanks'] };
  const collator = new Intl.Collator(undefined, { numeric: true, sensitivity: 'base' });
  function leadingNumber(s) { const m = /-?\d[\d,]*(\.\d+)?/.exec(s); return m ? parseFloat(m[0].replace(/,/g, '')) : Infinity; }
  function sortLines(text, mode, opts) {
    const o = opts || {};
    let arr = L.lines(text);
    if (o.dropEmpty) arr = arr.filter(l => l.trim());
    if (o.unique) arr = [...new Set(arr)];
    const idx = arr.map((l, i) => [l, i]);
    const by = {
      az: (a, b) => collator.compare(a[0], b[0]) || a[1] - b[1],
      num: (a, b) => (leadingNumber(a[0]) - leadingNumber(b[0])) || collator.compare(a[0], b[0]) || a[1] - b[1],
      len: (a, b) => [...a[0]].length - [...b[0]].length || a[1] - b[1]
    };
    if (mode === 'shuffle') return L.shuffle(arr, o.rand || L.rng());
    if (mode === 'reverse') return arr.slice().reverse();
    const cmp = by[mode];
    if (!cmp) L.fail('Choose a sort order.');
    const sorted = idx.sort(cmp).map(x => x[0]);
    return o.descending ? sorted.reverse() : sorted;
  }
  const spec = {
    inputs: [
      { id: 'text', label: 'Lines', type: 'textarea', value: 'item10\nitem2\nBanana\napple\nitem1' },
      { id: 'mode', label: 'Sort by', type: 'select', value: 'az', options: [{ value: 'az', label: 'A to Z (natural)' }, { value: 'num', label: 'Number in the line' }, { value: 'len', label: 'Length' }, { value: 'reverse', label: 'Reverse current order' }, { value: 'shuffle', label: 'Shuffle randomly' }] },
      { id: 'descending', label: 'Descending (Z to A, largest first)', type: 'checkbox', value: false },
      { id: 'unique', label: 'Remove duplicates', type: 'checkbox', value: false },
      { id: 'dropEmpty', label: 'Remove empty lines', type: 'checkbox', value: true }
    ],
    compute(v) {
      const text = String(v.text === undefined ? '' : v.text);
      if (text.length > 5000000) L.fail('The text is too long (over 5,000,000 characters).');
      const before = L.lines(text).length;
      const out = sortLines(text, v.mode, v);
      return { items: [{ label: 'Lines', value: String(out.length) }, { label: 'Lines removed', value: String(before - out.length) }, { label: 'Order', value: v.mode === 'shuffle' || v.mode === 'reverse' ? v.mode : (v.descending ? 'descending' : 'ascending') }],
        text: out.join('\n'), filename: 'sorted.txt' };
    }
  };
  return { meta, spec, sortLines };
});
