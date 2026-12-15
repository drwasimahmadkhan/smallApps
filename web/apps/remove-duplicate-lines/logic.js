(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'remove-duplicate-lines', name: 'Remove Duplicate Lines', tagline: 'Clean repeated lines from a list',
    features: ['Keeps the first copy in original order', 'Ignore case and extra spaces options', 'Drop empty lines', 'Shows how many were removed'] };
  function dedupe(text, opts) {
    const o = opts || {};
    const seen = new Set(), out = [];
    let removed = 0, empty = 0;
    for (const line of L.lines(text)) {
      if (o.dropEmpty && !line.trim()) { empty++; continue; }
      let key = o.trim ? line.trim().replace(/\s+/g, ' ') : line;
      if (o.ignoreCase) key = key.toLowerCase();
      if (seen.has(key)) { removed++; continue; }
      seen.add(key); out.push(o.trim ? line.trim() : line);
    }
    return { lines: out, removed, empty };
  }
  const spec = {
    inputs: [
      { id: 'text', label: 'List (one item per line)', type: 'textarea', value: 'apple\nBanana\napple\n banana \n\ncherry' },
      { id: 'ignoreCase', label: 'Ignore upper/lower case', type: 'checkbox', value: true },
      { id: 'trim', label: 'Ignore extra spaces', type: 'checkbox', value: true },
      { id: 'dropEmpty', label: 'Remove empty lines', type: 'checkbox', value: true }
    ],
    compute(v) {
      const r = dedupe(v.text, v);
      return { items: [{ label: 'Unique lines', value: String(r.lines.length) }, { label: 'Duplicates removed', value: String(r.removed) }, { label: 'Empty lines removed', value: String(r.empty) }],
        text: r.lines.join('\n'), filename: 'unique-lines.txt' };
    }
  };
  return { meta, spec, dedupe };
});
