(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'sort-lines', name: 'Sort Lines', tagline: 'Sort text lines alphabetically, numerically or by length',
    features: ['A to Z with natural number order (item2 before item10), ignoring case', 'By the number in each line (1,250 and 1,25,000 read as grouped numbers; lines without a number go last)', 'By length, reverse, or a fair random shuffle', 'Descending order keeps equal lines in their original order', 'Optional removal of exact duplicates and blank lines'] };
  const collator = new Intl.Collator(undefined, { numeric: true, sensitivity: 'base' });
  const GROUPED = /^-?(?:\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})+,\d{3})(?:\.\d+)?$/;
  /**
   * The first number in a line, or null. A minus counts only when it does not join two words
   * ("Room A-12" is 12), and commas count only as thousands or lakh grouping ("1,2,3" is 1).
   */
  function leadingNumber(s) {
    const m = /-?\d[\d,]*(?:\.\d+)?/.exec(s);
    if (!m) return null;
    let t = m[0];
    if (t[0] === '-' && m.index > 0 && /\w/.test(s[m.index - 1])) t = t.slice(1);
    if (t.includes(',') && !GROUPED.test(t)) t = t.split(',')[0];
    return parseFloat(t.replace(/,/g, ''));
  }
  const MODES = { az: 'A to Z', num: 'number', len: 'length', reverse: 'reverse', shuffle: 'shuffle' };
  function sortLines(text, mode, opts) {
    const o = opts || {};
    L.choice(MODES, mode, 'sort order');
    let arr = L.lines(text);
    if (o.dropEmpty) arr = arr.filter(l => l.trim());
    if (o.unique) arr = [...new Set(arr)];
    if (mode === 'shuffle') return L.shuffle(arr, o.rand || L.rng());
    if (mode === 'reverse') return arr.slice().reverse();
    const dir = o.descending ? -1 : 1;
    const by = {
      az: (a, b) => dir * collator.compare(a[0], b[0]),
      len: (a, b) => dir * ([...a[0]].length - [...b[0]].length),
      // Lines with no number stay at the end in both directions.
      num: (a, b) => (a[2] === null || b[2] === null ? (a[2] === null) - (b[2] === null) : dir * (a[2] - b[2])) || dir * collator.compare(a[0], b[0])
    };
    const idx = arr.map((l, i) => [l, i, mode === 'num' ? leadingNumber(l) : null]);
    // Equal lines keep their original order whichever way you sort (a stable sort).
    return idx.sort((a, b) => by[mode](a, b) || a[1] - b[1]).map(x => x[0]);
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
