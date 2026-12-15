(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'case-converter', name: 'Case Converter', tagline: 'UPPER, lower, Title and Sentence case',
    features: ['UPPER, lower, Title, Sentence case', 'camelCase, snake_case, kebab-case for code', 'Title case keeps small words lower'] };
  const SMALL = new Set(['a', 'an', 'and', 'as', 'at', 'but', 'by', 'for', 'in', 'nor', 'of', 'on', 'or', 'the', 'to', 'up', 'via', 'vs']);
  function words(t) { return String(t).replace(/([a-z0-9])([A-Z])/g, '$1 $2').split(/[^\p{L}\p{N}]+/u).filter(Boolean); }
  const cap = w => w.charAt(0).toUpperCase() + w.slice(1).toLowerCase();
  function convert(text, mode) {
    const t = String(text || '');
    switch (mode) {
      case 'upper': return t.toUpperCase();
      case 'lower': return t.toLowerCase();
      case 'title': {
        let i = 0;
        return t.toLowerCase().replace(/[\p{L}\p{N}][\p{L}\p{N}'’]*/gu, (w, off) => {
          const first = i++ === 0 || /[.:!?]\s*$/.test(t.slice(0, off));
          return !first && SMALL.has(w) ? w : cap(w);
        });
      }
      case 'sentence': return t.toLowerCase().replace(/(^\s*|[.!?]\s+|\n\s*)(\p{L})/gu, (m, p, c) => p + c.toUpperCase()).replace(/\bi\b/g, 'I');
      case 'camel': return words(t).map((w, i) => i ? cap(w) : w.toLowerCase()).join('');
      case 'pascal': return words(t).map(cap).join('');
      case 'snake': return words(t).map(w => w.toLowerCase()).join('_');
      case 'kebab': return words(t).map(w => w.toLowerCase()).join('-');
      case 'constant': return words(t).map(w => w.toUpperCase()).join('_');
      case 'toggle': return [...t].map(c => c === c.toUpperCase() ? c.toLowerCase() : c.toUpperCase()).join('');
      default: L.fail('Choose a case.');
    }
  }
  const spec = {
    inputs: [
      { id: 'text', label: 'Text', type: 'textarea', value: 'the quick brown fox jumps over the lazy dog. it was a sunny day.' },
      { id: 'mode', label: 'Convert to', type: 'select', value: 'title', options: [
        { value: 'upper', label: 'UPPER CASE' }, { value: 'lower', label: 'lower case' }, { value: 'title', label: 'Title Case' },
        { value: 'sentence', label: 'Sentence case' }, { value: 'camel', label: 'camelCase' }, { value: 'pascal', label: 'PascalCase' },
        { value: 'snake', label: 'snake_case' }, { value: 'kebab', label: 'kebab-case' }, { value: 'constant', label: 'CONSTANT_CASE' }, { value: 'toggle', label: 'tOGGLE cASE' }] }
    ],
    compute(v) { return { text: convert(v.text, v.mode), filename: 'converted.txt' }; }
  };
  return { meta, spec, convert };
});
