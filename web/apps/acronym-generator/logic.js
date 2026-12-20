(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'acronym-generator',
    name: 'Acronym Generator',
    tagline: 'Make an acronym from a phrase',
    features: ['First letters of each word, or the first 2 or 3 letters for a pronounceable name',
      'Skips small words like of, and, the (can be turned off)', 'CAPS, C.A.P.S. with dots or Title style',
      'Several phrases at once, one per line, with the words each acronym used']
  };
  const SMALL = new Set(['a', 'an', 'the', 'and', 'or', 'nor', 'but', 'of', 'for', 'in', 'on', 'at', 'to', 'by', 'with', 'from', 'as', 'into', 'per', 'via', 'vs']);
  const STYLES = ['upper', 'dots', 'title'];
  const MAX_LINES = 500;
  // L.num also reads 0x/0b/0o forms; only plain decimal numbers are accepted here.
  function num(value, label, opts) {
    const s = String(value === undefined || value === null ? '' : value).trim().replace(/,/g, '');
    if (s !== '' && !/^[+-]?(\d+\.?\d*|\.\d+)(e[+-]?\d+)?$/i.test(s)) L.fail(`Enter a valid number for ${label}.`);
    return L.num(value, label, opts);
  }

  /** Words of a phrase: runs of letters or digits; an apostrophe inside a word (Women's) keeps it whole. Hyphens split words. */
  function words(phrase) { return String(phrase).match(/[\p{L}\p{M}\p{N}]+(?:['’][\p{L}\p{M}]+)*/gu) || []; }

  function acronym(phrase, o) {
    const opts = Object.assign({ skipSmall: true, letters: 1, style: 'upper' }, o);
    const all = words(phrase);
    let used = opts.skipSmall ? all.filter(w => !SMALL.has(w.toLowerCase())) : all;
    if (!used.length) used = all; // a phrase made only of small words still gets an acronym
    const parts = used.map(w => Array.from(w.replace(/['’]/g, '')).slice(0, opts.letters).join(''));
    let out;
    if (opts.style === 'dots') out = parts.map(p => p.toUpperCase() + '.').join('');
    else if (opts.style === 'title') { const s = parts.join('').toLowerCase(); out = s.charAt(0).toUpperCase() + s.slice(1); }
    else out = parts.join('').toUpperCase();
    return { acronym: out, used, skipped: all.filter(w => !used.includes(w)) };
  }

  const STYLE_LABEL = { upper: 'CAPS (PIA)', dots: 'With dots (P.I.A.)', title: 'Title (Pia)' };

  const spec = {
    inputs: [
      { id: 'phrases', label: 'Phrase (or several, one per line)', type: 'textarea', value: 'Pakistan International Airlines\nFederal Board of Revenue\nState of the art', wide: true },
      { id: 'letters', label: 'Letters from each word', type: 'number', value: '1', help: '1 for PIA; 2 or 3 for a name you can say, like WAPO from Water and Power.' },
      { id: 'style', label: 'Style', type: 'select', value: 'upper', options: STYLES.map(s => ({ value: s, label: STYLE_LABEL[s] })) },
      { id: 'skipSmall', label: 'Skip small words (a, an, the, and, of, for, in, on, to ...)', type: 'checkbox', value: true }
    ],
    compute(v) {
      const lines = String(v.phrases === undefined || v.phrases === null ? '' : v.phrases).split(/\r?\n/).map(s => s.trim()).filter(Boolean);
      if (!lines.length) L.fail('Type a phrase, for example Federal Board of Revenue.');
      if (lines.length > MAX_LINES) L.fail('Use at most 500 phrases at a time.');
      const letters = num(v.letters, 'Letters from each word', { integer: true, min: 1, max: 3 });
      if (!STYLES.includes(v.style)) L.fail('Choose a style.');
      const rows = lines.map((p, i) => {
        const r = acronym(p, { skipSmall: !!v.skipSmall, letters, style: v.style });
        if (!r.used.length) L.fail(`Line ${i + 1}: "${p.slice(0, 40)}" has no letters or digits to use.`);
        return [p, r.acronym, r.used.join(' '), r.skipped.join(' ') || '—'];
      });
      const first = lines[0];
      const alt = acronym(first, { skipSmall: !v.skipSmall, letters, style: v.style }).acronym;
      return {
        items: [
          { label: lines.length > 1 ? `Acronym for "${first.slice(0, 40)}"` : 'Acronym', value: rows[0][1] },
          { label: v.skipSmall ? 'Counting small words too' : 'Skipping small words', value: alt },
          { label: 'With dots', value: acronym(first, { skipSmall: !!v.skipSmall, letters, style: 'dots' }).acronym },
          { label: 'Phrases', value: String(lines.length) }
        ],
        text: rows.map(r => r[1]).join('\n'), filename: 'acronyms.txt',
        table: { columns: ['Phrase', 'Acronym', 'Words used', 'Skipped'], rows }
      };
    }
  };
  return { meta, spec, acronym, words };
});
