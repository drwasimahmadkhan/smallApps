(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'text-reverser',
    name: 'Text Reverser',
    tagline: 'Reverse characters, words or lines',
    features: ['Reverse every character, the order of words, the letters inside each word, or the order of lines',
      'Keeps emoji, skin tones, flags and accented or Urdu letters whole instead of breaking them apart',
      'Keeps your spacing and Windows (CRLF) line breaks', 'Optionally reverse each line on its own or drop blank lines']
  };
  const MAX = 500000;
  const MODES = ['chars', 'words', 'letters', 'lines'];

  const seg = typeof Intl !== 'undefined' && Intl.Segmenter ? new Intl.Segmenter(undefined, { granularity: 'grapheme' }) : null;
  /** User-perceived characters (grapheme clusters), so 👍🏽 or é stay one character. */
  function graphemes(s) { return seg ? Array.from(seg.segment(s), x => x.segment) : Array.from(s); }
  function revChars(s) { return graphemes(s).reverse().join(''); }

  /** Swap the words of a line end to end while each gap keeps its own spacing. */
  function revWords(line) {
    const parts = line.split(/(\s+)/);
    const idx = [];
    parts.forEach((p, i) => { if (p && !/^\s+$/.test(p)) idx.push(i); });
    const words = idx.map(i => parts[i]).reverse();
    idx.forEach((i, k) => { parts[i] = words[k]; });
    return parts.join('');
  }
  function revLetters(line) { return line.split(/(\s+)/).map(p => /^\s*$/.test(p) ? p : revChars(p)).join(''); }

  function reverse(text, mode, o) {
    const opts = o || {};
    const s = String(text);
    const eol = /\r\n/.test(s) ? '\r\n' : '\n';
    let lines = s.split(/\r?\n/);
    if (opts.skipBlank) lines = lines.filter(l => l.trim() !== '');
    let out;
    if (mode === 'chars') out = (opts.perLine ? lines : lines.slice().reverse()).map(revChars);
    else if (mode === 'words') out = lines.map(revWords);
    else if (mode === 'letters') out = lines.map(revLetters);
    else if (mode === 'lines') out = lines.slice().reverse();
    else L.fail('Choose what to reverse.');
    return { text: out.join(eol), lines: lines.length };
  }

  const LABEL = { chars: 'Every character', words: 'Word order', letters: 'Letters in each word', lines: 'Line order' };

  const spec = {
    inputs: [
      { id: 'text', label: 'Text', type: 'textarea', value: 'Hello World 👋\nسلام دنیا\nOne two three', wide: true },
      { id: 'mode', label: 'Reverse', type: 'select', value: 'chars', options: MODES.map(m => ({ value: m, label: LABEL[m] })) },
      { id: 'perLine', label: 'Every character: reverse each line on its own (keep line order)', type: 'checkbox', value: false },
      { id: 'skipBlank', label: 'Drop blank lines', type: 'checkbox', value: false }
    ],
    compute(v) {
      const text = String(v.text === undefined || v.text === null ? '' : v.text);
      if (!text.trim()) L.fail('Type or paste some text to reverse.');
      if (text.length > MAX) L.fail('The text is too long (over 500,000 characters).');
      if (!MODES.includes(v.mode)) L.fail('Choose what to reverse.');
      const r = reverse(text, v.mode, { perLine: !!v.perLine, skipBlank: !!v.skipBlank });
      const words = text.split(/\s+/).filter(Boolean).length;
      return {
        items: [
          { label: 'Reversed', value: LABEL[v.mode] + (v.mode === 'chars' && v.perLine ? ' (line by line)' : '') },
          { label: 'Lines', value: L.fmtSmart(r.lines) },
          { label: 'Words', value: L.fmtSmart(words) },
          { label: 'Characters (not counting line breaks)', value: L.fmtSmart(graphemes(text.replace(/\r?\n/g, '')).length) }
        ],
        text: r.text, filename: 'reversed.txt'
      };
    }
  };
  return { meta, spec, reverse, revChars, revWords, graphemes };
});
