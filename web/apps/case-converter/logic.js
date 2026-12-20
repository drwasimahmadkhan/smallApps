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
  const isAcronym = w => w.length > 1 && /^[\p{Lu}\p{N}]+$/u.test(w) && /\p{Lu}/u.test(w);
  const WORD = () => /[\p{L}\p{N}][\p{L}\p{N}'’]*/gu;
  const allCaps = w => /\p{Lu}/u.test(w) && !/\p{Ll}/u.test(w);
  /**
   * Offsets of words to keep as written (NASA, PDF). Text with no lower-case
   * letters at all, or a run of 3 or more all-capital words, is shouting rather
   * than acronyms, so those words are converted like any other.
   */
  function acronymOffsets(t, all, keep) {
    const set = new Set();
    if (!keep || !/\p{Ll}/u.test(t)) return set;
    for (let i = 0; i < all.length;) {
      if (!allCaps(all[i][0])) { i++; continue; }
      let j = i, long = 0;
      while (j < all.length && allCaps(all[j][0])) { if (all[j][0].length > 1) long++; j++; }
      if (long < 3) for (let k = i; k < j; k++) if (isAcronym(all[k][0])) set.add(all[k].index);
      i = j;
    }
    return set;
  }
  function convert(text, mode, keepAcronyms) {
    const t = String(text || '');
    if (t.length > 5000000) L.fail('The text is too long (over 5,000,000 characters).');
    switch (mode) {
      case 'upper': return t.toUpperCase();
      case 'lower': return t.toLowerCase();
      case 'title': {
        const all = [...t.matchAll(WORD())];
        const keep = acronymOffsets(t, all, keepAcronyms);
        let out = '', prev = 0;
        all.forEach((m, i) => {
          const orig = m[0], off = m.index, gap = t.slice(prev, off), w = orig.toLowerCase();
          // only the gap since the previous word is checked, so long texts stay fast
          const edge = i === 0 || i === all.length - 1 || /[.:!?]\s*$/.test(gap);
          out += gap + (keep.has(off) ? orig : !edge && SMALL.has(w) ? w : cap(w));
          prev = off + orig.length;
        });
        return out + t.slice(prev);
      }
      case 'sentence': {
        const keep = acronymOffsets(t, [...t.matchAll(WORD())], keepAcronyms);
        const out = t.replace(WORD(), (w, off) => (keep.has(off) ? w : w.toLowerCase()));
        return out.replace(/(^\s*|[.!?]\s+|\n\s*)(\p{L})/gu, (m, p, c) => p + c.toUpperCase())
          .replace(/(?<![\p{L}\p{N}_])i(?![\p{L}\p{N}_]|\.\p{L})/gu, 'I');
      }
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
        { value: 'snake', label: 'snake_case' }, { value: 'kebab', label: 'kebab-case' }, { value: 'constant', label: 'CONSTANT_CASE' }, { value: 'toggle', label: 'tOGGLE cASE' }] },
      { id: 'acronyms', label: 'Keep acronyms like NASA or PDF in Title and Sentence case', type: 'checkbox', value: true }
    ],
    compute(v) {
      const out = convert(v.text, v.mode, v.acronyms !== false);
      return { items: [{ label: 'Characters', value: String([...out].length) }, { label: 'Words', value: String(words(out).length) }, { label: 'Lines', value: String(out ? out.split('\n').length : 0) }],
        text: out, filename: 'converted.txt' };
    }
  };
  return { meta, spec, convert };
});
