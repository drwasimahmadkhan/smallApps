(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'string-length-counter', name: 'String Length Counter', tagline: 'Characters, bytes and lines of any text',
    features: ['Visible characters (emoji and Urdu letters with marks count once), Unicode code points and UTF-16 units (JavaScript, Java, C# length)',
      'UTF-8 and UTF-16 byte size', 'Lines, line breaks (like wc -l) and the longest line', 'Checks a length limit such as VARCHAR(255) or a 160-character SMS'] };

  const seg = typeof Intl !== 'undefined' && Intl.Segmenter ? new Intl.Segmenter('en', { granularity: 'grapheme' }) : null;
  function graphemes(s) { return seg ? Array.from(seg.segment(s)).length : Array.from(s).length; }
  /** UTF-8 byte length; a lone surrogate is written as U+FFFD (3 bytes), as TextEncoder does. */
  function utf8Bytes(s) {
    let n = 0;
    for (const ch of s) {
      const c = ch.codePointAt(0);
      n += c < 0x80 ? 1 : c < 0x800 ? 2 : (c >= 0xD800 && c <= 0xDFFF) ? 3 : c < 0x10000 ? 3 : 4;
    }
    return n;
  }

  function measure(text) {
    const s = String(text);
    const lineList = s === '' ? [] : s.split(/\r\n|\r|\n/);
    const breaks = (s.match(/\r\n|\r|\n/g) || []).length;
    if (lineList.length > 1 && lineList[lineList.length - 1] === '') lineList.pop(); // a final line break does not start a new line
    const lens = lineList.map(graphemes);
    const longest = lens.length ? Math.max(...lens) : 0;
    return {
      graphemes: graphemes(s), codePoints: Array.from(s).length, utf16: s.length, utf8: utf8Bytes(s), utf16Bytes: s.length * 2,
      lines: lineList.length, breaks, longest, longestAt: lens.indexOf(longest) + 1,
      spaces: (s.match(/\s/gu) || []).length, noSpace: graphemes(s.replace(/\s/gu, '')), nonAscii: Array.from(s).filter(c => c.codePointAt(0) > 127).length
    };
  }

  const UNITS = { graphemes: 'characters', codePoints: 'code points', utf16: 'UTF-16 units', utf8: 'UTF-8 bytes' };
  const spec = {
    inputs: [
      { id: 'text', label: 'Text', type: 'textarea', rows: 8, wide: true, value: 'Salaam! سلام 👋🏽\nPrice: Rs 1,500' },
      { id: 'limit', label: 'Length limit to check (optional)', type: 'number', value: '255', placeholder: 'e.g. 160 or 255' },
      { id: 'unit', label: 'Limit is counted in', type: 'select', value: 'utf8', options: [
        { value: 'graphemes', label: 'Visible characters' }, { value: 'codePoints', label: 'Code points (MySQL utf8mb4 VARCHAR, Python len)' },
        { value: 'utf16', label: 'UTF-16 units (JavaScript, Java, maxlength)' }, { value: 'utf8', label: 'UTF-8 bytes (files, network, byte limits)' }] },
      { id: 'trim', label: 'Ignore spaces and line breaks at the start and end', type: 'checkbox', value: false }
    ],
    compute(v) {
      let text = String(v.text === undefined || v.text === null ? '' : v.text);
      if (text.length > 2000000) L.fail('Paste at most 2,000,000 characters.');
      if (v.trim) text = text.trim();
      const m = measure(text);
      const items = [
        { label: 'Characters (as you see them)', value: L.fmt(m.graphemes, 0) },
        { label: 'Unicode code points', value: L.fmt(m.codePoints, 0) },
        { label: 'UTF-16 units (JavaScript .length)', value: L.fmt(m.utf16, 0) },
        { label: 'UTF-8 bytes', value: L.fmt(m.utf8, 0) },
        { label: 'UTF-16 bytes', value: L.fmt(m.utf16Bytes, 0) },
        { label: 'Lines', value: L.fmt(m.lines, 0) + ` (${L.fmt(m.breaks, 0)} line break${m.breaks === 1 ? '' : 's'})` },
        { label: 'Longest line', value: m.lines ? `${L.fmt(m.longest, 0)} characters (line ${m.longestAt})` : '—' }
      ];
      const lim = String(v.limit === undefined || v.limit === null ? '' : v.limit).trim();
      if (lim !== '') {
        if (!/^\d[\d,]*$/.test(lim)) L.fail('The length limit must be a whole number like 255.');
        const n = L.num(lim, 'Length limit', { integer: true, min: 1, max: 100000000 });
        if (!Object.hasOwn(UNITS, v.unit)) L.fail('Choose how the limit is counted.');
        const used = m[v.unit];
        items.unshift({ label: `Limit ${L.fmt(n, 0)} ${UNITS[v.unit]}`, value: used <= n ? `Fits, ${L.fmt(n - used, 0)} to spare` : `Too long by ${L.fmt(used - n, 0)}` });
      }
      return {
        items,
        table: { columns: ['Measure', 'Count'], rows: [['Spaces, tabs and line breaks', L.fmt(m.spaces, 0)], ['Non-ASCII code points', L.fmt(m.nonAscii, 0)], ['Characters without spaces', L.fmt(m.noSpace, 0)]] },
        note: 'A browser text box turns every line break into a single LF, so pasted Windows (CRLF) text counts one byte less per line here than in the file.'
      };
    }
  };
  return { meta, spec, measure, utf8Bytes };
});
