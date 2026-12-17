(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'remove-duplicate-lines', name: 'Remove Duplicate Lines', tagline: 'Clean repeated lines from a list',
    features: ['Keeps the first copy in original order', 'Ignore case and extra spaces options', 'Drop empty lines', 'Shows how many were removed'] };
  function dedupe(text, opts) {
    const o = opts || {};
    const seen = new Map(), out = [];
    let removed = 0, empty = 0;
    for (const line of L.lines(text)) {
      if (!line.trim()) {
        // blank lines are either all removed or all kept (they separate groups; they are not "duplicates")
        if (o.dropEmpty) empty++; else out.push(o.trim ? '' : line);
        continue;
      }
      let key = o.trim ? line.trim().replace(/\s+/g, ' ') : line;
      if (o.ignoreCase) key = key.toLowerCase();
      if (seen.has(key)) { removed++; seen.get(key).count++; continue; }
      const kept = o.trim ? line.trim() : line;
      seen.set(key, { line: kept, count: 1 }); out.push(kept);
    }
    const dupes = [...seen.values()].filter(x => x.count > 1).sort((a, b) => b.count - a.count);
    return { lines: out, removed, empty, dupes, total: L.lines(text).length };
  }
  const spec = {
    inputs: [
      { id: 'text', label: 'List (one item per line)', type: 'textarea', value: 'apple\nBanana\napple\n banana \n\ncherry' },
      { id: 'ignoreCase', label: 'Ignore upper/lower case', type: 'checkbox', value: true },
      { id: 'trim', label: 'Ignore extra spaces', type: 'checkbox', value: true },
      { id: 'dropEmpty', label: 'Remove empty lines', type: 'checkbox', value: true }
    ],
    compute(v) {
      const text = String(v.text === undefined ? '' : v.text);
      if (!text.trim()) L.fail('Paste a list with one item per line.');
      if (text.length > 5000000) L.fail('The list is too long (over 5,000,000 characters).');
      const r = dedupe(text, v);
      return { items: [{ label: 'Lines kept', value: String(r.lines.length) }, { label: 'Duplicates removed', value: String(r.removed) }, { label: 'Empty lines removed', value: String(r.empty) }, { label: 'Lines read', value: String(r.total) }],
        text: r.lines.join('\n'), filename: 'unique-lines.txt',
        table: r.dupes.length ? { caption: r.dupes.length > 100 ? `Lines that were repeated (the 100 most repeated of ${r.dupes.length})` : 'Lines that were repeated', columns: ['Line', 'Times'], rows: r.dupes.slice(0, 100).map(d => [d.line, d.count]) } : undefined };
    }
  };
  return { meta, spec, dedupe };
});
