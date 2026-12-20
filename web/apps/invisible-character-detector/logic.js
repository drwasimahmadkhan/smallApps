(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'invisible-character-detector',
    name: 'Invisible Character Detector',
    tagline: 'Find zero-width and non-breaking characters',
    features: ['Zero-width spaces and joiners, byte-order marks, non-breaking and odd-width spaces, soft hyphens',
      'Hidden direction marks and control characters, invisible "tag" and filler characters', 'Line and column of every hit',
      'Clean copy or a marked-up copy; can keep the joiners Urdu, Persian and emoji need']
  };

  // [name, short tag, kind] — kind 'space' becomes a normal space when cleaned, 'joiner' can be kept, others are removed.
  const KNOWN = {
    0x00A0: ['No-break space', 'NBSP', 'space'], 0x202F: ['Narrow no-break space', 'NNBSP', 'space'], 0x2007: ['Figure space', 'FIGSP', 'space'],
    0x2000: ['En quad', 'NQSP', 'space'], 0x2001: ['Em quad', 'MQSP', 'space'], 0x2002: ['En space', 'ENSP', 'space'], 0x2003: ['Em space', 'EMSP', 'space'],
    0x2004: ['Three-per-em space', '3/MSP', 'space'], 0x2005: ['Four-per-em space', '4/MSP', 'space'], 0x2006: ['Six-per-em space', '6/MSP', 'space'],
    0x2008: ['Punctuation space', 'PUNCSP', 'space'], 0x2009: ['Thin space', 'THSP', 'space'], 0x200A: ['Hair space', 'HSP', 'space'],
    0x205F: ['Medium mathematical space', 'MMSP', 'space'], 0x3000: ['Ideographic space', 'IDSP', 'space'], 0x1680: ['Ogham space mark', 'OGHAM', 'space'],
    0x200B: ['Zero-width space', 'ZWSP', 'remove'], 0x2060: ['Word joiner', 'WJ', 'remove'], 0xFEFF: ['Byte-order mark / zero-width no-break space', 'BOM', 'remove'],
    0x200C: ['Zero-width non-joiner', 'ZWNJ', 'joiner'], 0x200D: ['Zero-width joiner', 'ZWJ', 'joiner'],
    0x00AD: ['Soft hyphen', 'SHY', 'remove'], 0x034F: ['Combining grapheme joiner', 'CGJ', 'remove'], 0x180E: ['Mongolian vowel separator', 'MVS', 'remove'],
    0x200E: ['Left-to-right mark', 'LRM', 'remove'], 0x200F: ['Right-to-left mark', 'RLM', 'remove'], 0x061C: ['Arabic letter mark', 'ALM', 'remove'],
    0x202A: ['Left-to-right embedding', 'LRE', 'remove'], 0x202B: ['Right-to-left embedding', 'RLE', 'remove'], 0x202C: ['Pop directional formatting', 'PDF', 'remove'],
    0x202D: ['Left-to-right override', 'LRO', 'remove'], 0x202E: ['Right-to-left override', 'RLO', 'remove'], 0x2066: ['Left-to-right isolate', 'LRI', 'remove'],
    0x2067: ['Right-to-left isolate', 'RLI', 'remove'], 0x2068: ['First strong isolate', 'FSI', 'remove'], 0x2069: ['Pop directional isolate', 'PDI', 'remove'],
    0x2061: ['Function application', 'FA', 'remove'], 0x2062: ['Invisible times', 'IT', 'remove'], 0x2063: ['Invisible separator', 'IS', 'remove'], 0x2064: ['Invisible plus', 'IP', 'remove'],
    0x115F: ['Hangul choseong filler', 'HCF', 'remove'], 0x1160: ['Hangul jungseong filler', 'HJF', 'remove'], 0x3164: ['Hangul filler', 'HF', 'remove'], 0xFFA0: ['Halfwidth Hangul filler', 'HHF', 'remove'],
    0x2800: ['Braille pattern blank', 'BRAILLE', 'remove'], 0xFFF9: ['Interlinear annotation anchor', 'IAA', 'remove'], 0xFFFA: ['Interlinear annotation separator', 'IAS', 'remove'], 0xFFFB: ['Interlinear annotation terminator', 'IAT', 'remove']
  };

  function hex(cp) { return 'U+' + cp.toString(16).toUpperCase().padStart(4, '0'); }

  /** Describe one code point if it is invisible or suspicious, else null. */
  function classify(cp) {
    if (KNOWN[cp]) return KNOWN[cp];
    if (cp === 9 || cp === 10 || cp === 13) return null;
    if (cp < 0x20 || cp === 0x7F) return ['Control character', 'CTRL-' + cp.toString(16).toUpperCase().padStart(2, '0'), 'remove'];
    if (cp >= 0x80 && cp <= 0x9F) return ['C1 control character', 'C1-' + cp.toString(16).toUpperCase(), 'remove'];
    if (cp >= 0xFE00 && cp <= 0xFE0F) return ['Variation selector ' + (cp - 0xFE00 + 1), 'VS' + (cp - 0xFE00 + 1), 'joiner'];
    if (cp >= 0xE0100 && cp <= 0xE01EF) return ['Variation selector ' + (cp - 0xE0100 + 17), 'VS' + (cp - 0xE0100 + 17), 'remove'];
    if (cp >= 0xE0000 && cp <= 0xE007F) return ['Tag character (hidden text)', 'TAG', 'remove'];
    if (cp === 0x2028) return ['Line separator', 'LSEP', 'break'];
    if (cp === 0x2029) return ['Paragraph separator', 'PSEP', 'break'];
    return null;
  }

  function scan(text, keepJoiners) {
    const hits = [], counts = new Map();
    let line = 1, col = 0, clean = '', marked = '';
    for (const ch of String(text)) {
      const cp = ch.codePointAt(0);
      col++;
      const c = classify(cp);
      if (c) {
        hits.push({ line, col, cp, name: c[0], tag: c[1], kind: c[2] });
        const k = c[0];
        counts.set(k, (counts.get(k) || 0) + 1);
        marked += '⟦' + c[1] + '⟧' + (c[2] === 'joiner' && keepJoiners ? ch : '');
        clean += c[2] === 'space' ? ' ' : c[2] === 'break' ? '\n' : c[2] === 'joiner' && keepJoiners ? ch : '';
      } else { clean += ch; marked += ch; }
      if (ch === '\n') { line++; col = 0; }
    }
    return { hits, counts, clean, marked };
  }

  const spec = {
    inputs: [
      { id: 'text', label: 'Paste text to check', type: 'textarea', value: 'Price: Rs 500​ per kg\nکتاب‌یں', wide: true },
      { id: 'show', label: 'Show', type: 'select', value: 'marked', options: [{ value: 'marked', label: 'Text with hidden characters marked' }, { value: 'clean', label: 'Cleaned text' }] },
      { id: 'keepJoiners', label: 'Keep ZWNJ, ZWJ and emoji variation selectors (needed in Urdu, Persian and emoji)', type: 'checkbox', value: true }
    ],
    compute(v) {
      const text = String(v.text === undefined ? '' : v.text);
      if (!text) L.fail('Paste some text to check.');
      if (text.length > 2000000) L.fail('The text is too long (over 2 million characters).');
      if (v.show !== 'marked' && v.show !== 'clean') L.fail('Choose what to show.');
      const r = scan(text, !!v.keepJoiners);
      const removed = r.hits.filter(h => h.kind === 'remove' || (h.kind === 'joiner' && !v.keepJoiners)).length;
      const spaces = r.hits.filter(h => h.kind === 'space').length;
      const kept = r.hits.filter(h => h.kind === 'joiner' && v.keepJoiners).length;
      const items = [
        { label: 'Hidden or unusual characters', value: String(r.hits.length), highlight: true },
        { label: 'Removed when cleaned', value: String(removed) },
        { label: 'Turned into normal spaces', value: String(spaces) },
        { label: 'Kept (joiners)', value: String(kept) }
      ];
      for (const [name, n] of [...r.counts].sort((a, b) => b[1] - a[1])) items.push({ label: name, value: String(n) });
      return {
        items,
        text: v.show === 'clean' ? r.clean : r.marked,
        filename: v.show === 'clean' ? 'cleaned.txt' : 'marked.txt',
        table: { caption: r.hits.length ? 'Where they are (column counts characters, starting at 1)' : 'No hidden characters found',
          columns: ['Line', 'Column', 'Code', 'Character', 'When cleaned'],
          rows: r.hits.map(h => [h.line, h.col, hex(h.cp), h.name, h.kind === 'space' ? 'normal space' : h.kind === 'break' ? 'line break' : h.kind === 'joiner' && v.keepJoiners ? 'kept' : 'removed']), limit: 2000 },
        note: r.hits.length ? 'Zero-width non-joiners are normal in Urdu and Persian typing, and joiners are part of many emoji; keep them unless you know they are unwanted. Tag characters also appear in the England, Scotland and Wales flag emoji.' : 'Nothing hidden: the text has only ordinary characters, tabs and line breaks.'
      };
    }
  };
  return { meta, spec, scan, classify };
});
