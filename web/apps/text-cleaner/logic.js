(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'text-cleaner', name: 'Text Cleaner', tagline: 'Strip extra spaces, line breaks and invisible characters',
    features: ['Removes zero-width and other invisible characters', 'Joins lines broken by PDF copy-paste', 'Straightens curly quotes', 'Shows exactly what was changed'] };
  const INVISIBLE = /[\u200B\u2060\uFEFF\u00AD\u202A-\u202E\u2066-\u2069]/g;
  // Zero-width joiner / non-joiner are needed inside Urdu, Persian and Hindi words and emoji such as
  // family groups, so they are removed only when they sit between plain (ASCII) characters or at an edge.
  const STRAY_JOINER = /(^|[\x00-\x7F])[\u200C\u200D]+(?=[\x00-\x7F]|$)/gm;
  function clean(text, o) {
    let s = String(text);
    const stats = {};
    const crlf = (s.match(/\r\n?/g) || []).length;
    if (crlf) { s = s.replace(/\r\n?/g, '\n'); stats['Windows line breaks made plain'] = crlf; }
    const count = (re, name, fn) => { let n = 0; s = s.replace(re, (...a) => { n++; return fn(...a); }); if (n) stats[name] = (stats[name] || 0) + n; };
    if (o.invisible) { count(INVISIBLE, 'Invisible characters removed', () => ''); count(STRAY_JOINER, 'Invisible characters removed', (m, a) => a); }
    if (o.nbsp) count(/[  -   　]/g, 'Odd spaces made normal', () => ' ');
    if (o.quotes) { count(/[‘’‚‛′]/g, 'Quotes straightened', () => "'"); count(/[“”„‟″]/g, 'Quotes straightened', () => '"'); }
    if (o.dashes) count(/[‒–—―]/g, 'Dashes made plain', () => '-');
    if (o.joinLines) count(/([^\n])\n(?=[^\n])/g, 'Broken lines joined', (m, a) => a + ' ');
    if (o.spaces) { count(/[ \t]{2,}/g, 'Repeated spaces removed', () => ' '); s = s.split('\n').map(l => l.trim()).join('\n'); }
    if (o.blankLines) count(/\n{3,}/g, 'Extra blank lines removed', () => '\n\n');
    const t = s.trim();
    if (t !== s.replace(/\n$/, '')) stats['Blank space trimmed from start and end'] = 1;
    return { text: t + (t ? '\n' : ''), stats };
  }
  const spec = {
    inputs: [
      { id: 'text', label: 'Text', type: 'textarea', value: '  This  line was\ncopied from a PDF​ and has “curly” quotes.\n\n\n\nNew  paragraph.  ' },
      { id: 'spaces', label: 'Remove extra spaces', type: 'checkbox', value: true },
      { id: 'invisible', label: 'Remove invisible characters', type: 'checkbox', value: true },
      { id: 'nbsp', label: 'Turn odd spaces into normal spaces', type: 'checkbox', value: true },
      { id: 'joinLines', label: 'Join lines inside paragraphs (PDF text)', type: 'checkbox', value: false },
      { id: 'blankLines', label: 'At most one blank line between paragraphs', type: 'checkbox', value: true },
      { id: 'quotes', label: 'Straighten curly quotes', type: 'checkbox', value: false },
      { id: 'dashes', label: 'Turn long dashes into -', type: 'checkbox', value: false }
    ],
    compute(v) {
      const text = String(v.text === undefined ? '' : v.text);
      if (!text.trim()) L.fail('Paste some text to clean.');
      if (text.length > 5000000) L.fail('The text is too long (over 5,000,000 characters).');
      const r = clean(text, v);
      const items = Object.entries(r.stats).map(([k, n]) => ({ label: k, value: String(n) }));
      if (!items.length) items.push({ label: 'Changes', value: 'None needed' });
      items.push({ label: 'Characters', value: `${[...text].length} → ${[...r.text].length}` });
      return { items, text: r.text, filename: 'clean.txt' };
    }
  };
  return { meta, spec, clean };
});
