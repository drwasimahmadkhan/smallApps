(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'case-converter-for-code', name: 'Case Converter for Code', tagline: 'camelCase, snake_case, kebab-case and PascalCase',
    features: ['Convert many identifiers at once, one per line', 'Understands any input style: camelCase, snake_case, kebab-case, spaces, acronyms like XMLHttpRequest',
      'camel, Pascal, snake, kebab, CONSTANT, dot, Train-Case and Title Case', 'Keep acronyms (parseHTTPResponse), numbers and a leading _ the way you want',
      'Warns when a result is not a valid identifier'] };

  const CASES = [
    { id: 'camel', label: 'camelCase' }, { id: 'pascal', label: 'PascalCase' }, { id: 'snake', label: 'snake_case' },
    { id: 'kebab', label: 'kebab-case' }, { id: 'constant', label: 'CONSTANT_CASE' }, { id: 'dot', label: 'dot.case' },
    { id: 'train', label: 'Train-Case' }, { id: 'title', label: 'Title Case' }];

  /** Split one identifier into words. Digits stay with the word before them unless `separateNumbers`. */
  function splitWords(s, separateNumbers) {
    let t = String(s)
      .replace(/([\p{Ll}\p{N}])(?=\p{Lu})/gu, '$1 ')            // fooBar, base64Encode -> foo Bar, base64 Encode
      .replace(/(\p{Lu}+)(?=\p{Lu}\p{Ll})/gu, '$1 ');           // XMLHttp -> XML Http
    if (separateNumbers) t = t.replace(/(\p{L})(?=\p{N})/gu, '$1 ').replace(/(\p{N})(?=\p{L})/gu, '$1 ');
    return t.split(/[^\p{L}\p{N}]+/u).filter(Boolean);
  }

  const isAcronym = w => w.length > 1 && /^[\p{Lu}\p{N}]+$/u.test(w) && /\p{Lu}.*\p{Lu}/u.test(w);
  const cap = (w, keep) => keep && isAcronym(w) ? w : w.charAt(0).toUpperCase() + w.slice(1).toLowerCase();

  function convertWords(words, to, keepAcronyms) {
    const lower = words.map(w => w.toLowerCase());
    switch (to) {
      case 'camel': return lower[0] + words.slice(1).map(w => cap(w, keepAcronyms)).join('');
      case 'pascal': return words.map(w => cap(w, keepAcronyms)).join('');
      case 'snake': return lower.join('_');
      case 'kebab': return lower.join('-');
      case 'constant': return words.map(w => w.toUpperCase()).join('_');
      case 'dot': return lower.join('.');
      case 'train': return words.map(w => cap(w, keepAcronyms)).join('-');
      case 'title': return words.map(w => cap(w, keepAcronyms)).join(' ');
      default: return L.fail('Choose a case to convert to.');
    }
  }

  /** Convert one identifier; returns every case plus a warning when the result cannot be a variable name. */
  function convert(identifier, opts) {
    const o = opts || {};
    const raw = String(identifier).trim();
    const prefix = o.keepPrefix ? (/^[_$]+/.exec(raw) || [''])[0] : '';
    const words = splitWords(raw, o.separateNumbers);
    if (!words.length) return null;
    const out = {};
    for (const c of CASES) {
      const body = convertWords(words, c.id, o.keepAcronyms);
      out[c.id] = (c.id === 'title' ? '' : prefix) + body;
    }
    const note = /^\p{N}/u.test(words[0]) ? 'Starts with a digit: not a valid name in most languages' : '';
    return { words, cases: out, note };
  }

  function convertAll(text, opts) {
    const lines = L.lines(text).map(s => s.trim()).filter(Boolean);
    if (!lines.length) L.fail('Type or paste at least one name to convert.');
    if (lines.length > 5000) L.fail('Convert at most 5,000 names at a time.');
    return lines.map((line, i) => {
      if (line.length > 300) L.fail(`Line ${i + 1} is too long (over 300 characters); put one name per line.`);
      const r = convert(line, opts);
      if (!r) L.fail(`Line ${i + 1} ("${line}") has no letters or digits to convert.`);
      return Object.assign({ input: line }, r);
    });
  }

  const spec = {
    inputs: [
      { id: 'names', label: 'Names (one per line, any style)', type: 'textarea', rows: 7, value: 'user_id\nXMLHttpRequest\nparseHTTPResponse\nbase64Encode\ncontent-type\n_privateField\nfirst name' },
      { id: 'to', label: 'Convert to', type: 'select', value: 'camel', options: CASES.map(c => ({ value: c.id, label: c.label })) },
      { id: 'keepAcronyms', label: 'Keep acronyms in capitals (parseHTTPResponse, not parseHttpResponse)', type: 'checkbox', value: false },
      { id: 'separateNumbers', label: 'Treat numbers as separate words (base_64_encode)', type: 'checkbox', value: false },
      { id: 'keepPrefix', label: 'Keep a leading _ or $ (like _private)', type: 'checkbox', value: true }
    ],
    compute(v) {
      if (!CASES.some(c => c.id === v.to)) L.fail('Choose a case to convert to.');
      const rows = convertAll(v.names, v);
      const label = CASES.find(c => c.id === v.to).label;
      const bad = rows.filter(r => r.note).length;
      return {
        items: [{ label: label, value: rows[0].cases[v.to] + (rows.length > 1 ? ` (+${rows.length - 1} more)` : '') }, { label: 'Names converted', value: String(rows.length) },
          { label: 'Words found in the first name', value: rows[0].words.join(' · ') }, { label: 'Not valid as identifiers', value: bad ? `${bad} (start with a digit)` : 'none' }],
        text: rows.map(r => r.cases[v.to]).join('\n'), filename: 'names.txt',
        table: { columns: ['Input', 'camelCase', 'PascalCase', 'snake_case', 'kebab-case', 'CONSTANT_CASE', 'Note'], rows: rows.map(r => [r.input, r.cases.camel, r.cases.pascal, r.cases.snake, r.cases.kebab, r.cases.constant, r.note]) }
      };
    }
  };
  return { meta, spec, splitWords, convert, convertAll };
});
