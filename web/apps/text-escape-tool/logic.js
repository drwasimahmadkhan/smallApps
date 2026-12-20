(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'text-escape-tool', name: 'Text Escape Tool', tagline: 'Escape strings for JSON, JavaScript or SQL',
    features: ['JSON strings, JavaScript strings in single, double or backtick quotes', 'Standard SQL and MySQL string literals', 'Escape or unescape, with or without the surrounding quotes', 'Control characters, line separators and broken surrogates handled safely', 'Counts how many characters were escaped']
  };

  const TARGETS = {
    json: 'JSON string',
    jsSingle: "JavaScript 'single quotes'",
    jsDouble: 'JavaScript "double quotes"',
    jsTemplate: 'JavaScript `template literal`',
    sql: "SQL (standard: ' doubled)",
    mysql: 'MySQL (backslash escapes)'
  };
  const QUOTE = { json: '"', jsSingle: "'", jsDouble: '"', jsTemplate: '`', sql: "'", mysql: "'" };
  const hex = (n, w) => n.toString(16).toUpperCase().padStart(w, '0');

  /** Escape text for a target. Returns { text, count } where count = characters that needed escaping. */
  function escape(text, target) {
    const s = String(text);
    let out = '', count = 0;
    const put = (raw, esc) => { if (esc === raw) out += raw; else { out += esc; count++; } };
    if (target === 'json') {
      for (const ch of s) put(ch, JSON.stringify(ch).slice(1, -1));
      return { text: out, count };
    }
    if (target === 'sql') {
      for (const ch of s) put(ch, ch === "'" ? "''" : ch);
      return { text: out, count };
    }
    if (target === 'mysql') {
      const map = { '\\': '\\\\', "'": "\\'", '"': '\\"', '\n': '\\n', '\r': '\\r', '\0': '\\0', '\x1a': '\\Z' };
      for (const ch of s) put(ch, map[ch] || ch);
      return { text: out, count };
    }
    const q = QUOTE[target];
    const named = { '\\': '\\\\', '\n': '\\n', '\r': '\\r', '\t': '\\t', '\b': '\\b', '\f': '\\f', '\v': '\\v' };
    for (let i = 0; i < s.length; i++) {
      const c = s.charCodeAt(i);
      const ch = s[i];
      if (c >= 0xD800 && c <= 0xDBFF && i + 1 < s.length && s.charCodeAt(i + 1) >= 0xDC00 && s.charCodeAt(i + 1) <= 0xDFFF) { out += ch + s[i + 1]; i++; continue; }
      if (c >= 0xD800 && c <= 0xDFFF) { put(ch, '\\u' + hex(c, 4)); continue; }
      if (target === 'jsTemplate') {
        if (ch === '\n') { out += ch; continue; }
        if (ch === '`') { put(ch, '\\`'); continue; }
        if (ch === '$' && s[i + 1] === '{') { put(ch, '\\$'); continue; }
      }
      if (ch === q) { put(ch, '\\' + q); continue; }
      if (named[ch]) { put(ch, named[ch]); continue; }
      if (c < 0x20 || c === 0x7F) { put(ch, '\\x' + hex(c, 2)); continue; }
      if (c === 0x2028 || c === 0x2029) { put(ch, '\\u' + hex(c, 4)); continue; }
      out += ch;
    }
    return { text: out, count };
  }

  /** Undo escaping. Refuses text that could not have come from the target with a friendly message. */
  function unescape(text, target) {
    const raw = String(text);
    const q = QUOTE[target];
    const t = raw.trim();
    const s = t.length >= 2 && t[0] === q && t[t.length - 1] === q ? t.slice(1, -1) : raw;
    let count = 0;
    if (target === 'json') {
      try { const v = JSON.parse('"' + s + '"'); count = (s.match(/\\(u[0-9a-fA-F]{4}|[\s\S])/g) || []).length; return { text: v, count }; }
      catch (e) { L.fail('This is not a valid JSON string body. Inside JSON, " and \\ must be escaped and line breaks written as \\n.'); }
    }
    if (target === 'sql') {
      let out = '';
      for (let i = 0; i < s.length; i++) {
        if (s[i] === "'") {
          if (s[i + 1] !== "'") L.fail(`A single quote at character ${i + 1} is not doubled. In SQL a quote inside text is written as ''.`);
          out += "'"; i++; count++;
        } else out += s[i];
      }
      return { text: out, count };
    }
    let out = '';
    for (let i = 0; i < s.length; i++) {
      const ch = s[i];
      if (ch !== '\\') { out += ch; continue; }
      const n = s[i + 1];
      if (n === undefined) L.fail('The text ends with a lone backslash.');
      count++;
      if (target === 'mysql') {
        const m = { '0': '\0', "'": "'", '"': '"', b: '\b', n: '\n', r: '\r', t: '\t', Z: '\x1a', '\\': '\\', '%': '\\%', _: '\\_' };
        out += n in m ? m[n] : n; i++; continue;
      }
      const simple = { n: '\n', r: '\r', t: '\t', b: '\b', f: '\f', v: '\v', "'": "'", '"': '"', '\\': '\\', '`': '`', $: '$' };
      if (n in simple) { out += simple[n]; i++; continue; }
      if (n === '0' && !/[0-9]/.test(s[i + 2] || '')) { out += '\0'; i++; continue; }
      if (/[0-9]/.test(n)) L.fail(`Old-style octal escape \\${n} at character ${i + 1} is not allowed in modern JavaScript. Use \\x or \\u instead.`);
      if (n === 'x') {
        const h = s.slice(i + 2, i + 4);
        if (!/^[0-9a-fA-F]{2}$/.test(h)) L.fail(`\\x at character ${i + 1} needs two hex digits.`);
        out += String.fromCharCode(parseInt(h, 16)); i += 3; continue;
      }
      if (n === 'u') {
        if (s[i + 2] === '{') {
          const end = s.indexOf('}', i + 3);
          const h = end < 0 ? '' : s.slice(i + 3, end);
          if (!/^[0-9a-fA-F]{1,6}$/.test(h) || parseInt(h, 16) > 0x10FFFF) L.fail(`\\u{...} at character ${i + 1} needs a code point between 0 and 10FFFF.`);
          out += String.fromCodePoint(parseInt(h, 16)); i = end; continue;
        }
        const h = s.slice(i + 2, i + 6);
        if (!/^[0-9a-fA-F]{4}$/.test(h)) L.fail(`\\u at character ${i + 1} needs four hex digits.`);
        out += String.fromCharCode(parseInt(h, 16)); i += 5; continue;
      }
      if (n === '\n' || n === '\r') { i++; if (n === '\r' && s[i + 1] === '\n') i++; continue; }
      out += n; i++;
    }
    return { text: out, count };
  }

  const spec = {
    inputs: [
      { id: 'text', label: 'Text', type: 'textarea', rows: 8, wide: true, value: 'Ali\'s "quote"\nPath: C:\\temp\tdone' },
      { id: 'target', label: 'Escape for', type: 'select', value: 'json', options: Object.keys(TARGETS).map(k => ({ value: k, label: TARGETS[k] })) },
      { id: 'mode', label: 'Direction', type: 'select', value: 'escape', options: [{ value: 'escape', label: 'Escape (text → code)' }, { value: 'unescape', label: 'Unescape (code → text)' }] },
      { id: 'wrap', label: 'Add the surrounding quotes', type: 'checkbox', value: true, help: 'When unescaping, surrounding quotes are removed if present.' }
    ],
    compute(v) {
      if (!Object.prototype.hasOwnProperty.call(TARGETS, v.target)) L.fail('Choose what to escape the text for.');
      if (!['escape', 'unescape'].includes(v.mode)) L.fail('Choose escape or unescape.');
      const text = String(v.text === undefined || v.text === null ? '' : v.text);
      if (text.length > 2000000) L.fail('The text is too long. Use at most 2 million characters.');
      const q = QUOTE[v.target];
      const r = v.mode === 'escape' ? escape(text, v.target) : unescape(text, v.target);
      const out = v.mode === 'escape' && v.wrap ? q + r.text + q : r.text;
      const notes = [];
      if (v.target === 'sql') notes.push('Standard SQL (PostgreSQL, SQL Server, SQLite, Oracle) only doubles the single quote. Prefer parameterised queries over building SQL from text.');
      if (v.target === 'mysql') notes.push('MySQL backslash escapes do not apply when NO_BACKSLASH_ESCAPES is on. Prefer parameterised queries.');
      if (v.target === 'jsTemplate') notes.push('Line breaks stay as real line breaks inside a template literal; ${ is escaped so nothing is evaluated.');
      return {
        items: [
          { label: v.mode === 'escape' ? 'Characters escaped' : 'Escape sequences decoded', value: String(r.count) },
          { label: 'Length', value: `${text.length} → ${out.length} characters` },
          { label: 'Lines', value: `${L.lines(text).length} → ${L.lines(out).length}` }
        ],
        text: out,
        filename: 'escaped.txt',
        note: notes.join(' ') || undefined
      };
    }
  };
  return { meta, spec, escape, unescape };
});
