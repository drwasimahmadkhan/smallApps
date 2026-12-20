(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'bulk-text-prefix-suffix', name: 'Bulk Text Prefix/Suffix', tagline: 'Add text to the start or end of every line',
    features: ['Prefix, suffix or both on every line', 'Wrap values in quotes for SQL or code lists', 'Join everything into one line with a separator', 'Skip blank lines'] };
  function apply(text, o) {
    let ls = L.lines(String(text).replace(/\r?\n$/, ''));
    if (o.trim) ls = ls.map(l => l.trim());
    if (o.skipBlank) ls = ls.filter(l => l.trim());
    const q = o.quote === 'single' ? "'" : o.quote === 'double' ? '"' : '';
    const esc = l => q === "'" ? l.replace(/'/g, "''") : q === '"' ? l.replace(/\\/g, '\\\\').replace(/"/g, '\\"') : l;
    const out = ls.map(l => o.prefix + q + esc(l) + q + o.suffix);
    return o.join ? out.join(o.joinWith) : out.join('\n');
  }
  const spec = {
    inputs: [
      { id: 'text', label: 'Lines', type: 'textarea', value: 'PK-1001\nPK-1002\n\nPK-1003' },
      { id: 'prefix', label: 'Add before each line', value: '' },
      { id: 'suffix', label: 'Add after each line', value: '' },
      { id: 'quote', label: 'Wrap each line in', type: 'select', value: 'single', options: [{ value: 'none', label: 'Nothing' }, { value: 'single', label: "'single quotes' (SQL)" }, { value: 'double', label: '"double quotes"' }] },
      { id: 'join', label: 'Join into one line', type: 'checkbox', value: true },
      { id: 'joinWith', label: 'Join with', value: ', ' },
      { id: 'trim', label: 'Trim spaces on each line', type: 'checkbox', value: true },
      { id: 'skipBlank', label: 'Skip blank lines', type: 'checkbox', value: true }
    ],
    compute(v) {
      if (!String(v.text || '').trim()) L.fail('Paste some lines.');
      if (!['none', 'single', 'double'].includes(v.quote || 'none')) L.fail('Choose how to wrap each line.');
      // let people type \n or \t in the separator box
      const joinWith = (v.joinWith === undefined ? ', ' : String(v.joinWith)).replace(/\\n/g, '\n').replace(/\\t/g, '\t');
      const o = { prefix: v.prefix || '', suffix: v.suffix || '', quote: v.quote || 'none', join: v.join, joinWith, trim: v.trim, skipBlank: v.skipBlank };
      const out = apply(v.text, o);
      const count = apply(v.text, { ...o, prefix: '', suffix: '', quote: 'none', join: false }).split('\n').length;
      return { items: [{ label: 'Lines used', value: String(count) }, { label: 'Characters', value: String(out.length) }, { label: 'Output', value: (n => n === 1 ? 'one line' : n + ' lines')(out.split('\n').length) }], text: out, filename: 'lines.txt' };
    }
  };
  return { meta, spec, apply };
});
