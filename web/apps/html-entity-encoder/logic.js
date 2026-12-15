(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'html-entity-encoder', name: 'HTML Entity Encoder', tagline: 'Escape and unescape HTML entities',
    features: ['Safe escaping of < > & " \'', 'Optional encoding of every non-ASCII character', 'Decodes named, decimal and hex entities', 'Works offline'] };
  const NAMED = { amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", nbsp: ' ', copy: '©', reg: '®', trade: '™', hellip: '…', mdash: '—', ndash: '–', lsquo: '‘', rsquo: '’', ldquo: '“', rdquo: '”', bull: '•', middot: '·', deg: '°', plusmn: '±', times: '×', divide: '÷', euro: '€', pound: '£', yen: '¥', cent: '¢', sect: '§', para: '¶', laquo: '«', raquo: '»', frac12: '½', frac14: '¼', frac34: '¾', larr: '←', rarr: '→', uarr: '↑', darr: '↓', hearts: '♥', check: '✓' };
  function encode(text, all) {
    let out = '';
    for (const ch of String(text)) {
      const c = ch.codePointAt(0);
      if (ch === '&') out += '&amp;'; else if (ch === '<') out += '&lt;'; else if (ch === '>') out += '&gt;';
      else if (ch === '"') out += '&quot;'; else if (ch === "'") out += '&#39;';
      else if (all && c > 126) out += '&#' + c + ';';
      else out += ch;
    }
    return out;
  }
  function decode(text) {
    return String(text).replace(/&(#x[0-9a-f]+|#\d+|[a-z][a-z0-9]*);/gi, (m, e) => {
      if (e[0] === '#') {
        const c = e[1] === 'x' || e[1] === 'X' ? parseInt(e.slice(2), 16) : parseInt(e.slice(1), 10);
        return c > 0 && c <= 0x10ffff && !(c >= 0xd800 && c <= 0xdfff) ? String.fromCodePoint(c) : m;
      }
      return Object.prototype.hasOwnProperty.call(NAMED, e) ? NAMED[e] : m; // names are case-sensitive in HTML
    });
  }
  const spec = {
    inputs: [
      { id: 'text', label: 'Text or HTML', type: 'textarea', value: '<p class="note">Fish & chips — 5 > 3</p>' },
      { id: 'mode', label: 'Action', type: 'select', value: 'encode', options: [{ value: 'encode', label: 'Escape (text → safe HTML)' }, { value: 'decode', label: 'Unescape (entities → text)' }] },
      { id: 'all', label: 'Also escape every non-English character', type: 'checkbox', value: false }
    ],
    compute(v) {
      const out = v.mode === 'decode' ? decode(v.text) : encode(v.text, v.all);
      return { items: [{ label: 'Characters', value: `${String(v.text).length} → ${out.length}` }], text: out, filename: v.mode === 'decode' ? 'decoded.txt' : 'escaped.html' };
    }
  };
  return { meta, spec, encode, decode };
});
