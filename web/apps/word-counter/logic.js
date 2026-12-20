(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'word-counter', name: 'Word Counter', tagline: 'Words, characters, sentences and reading time',
    features: ['Words, characters with and without spaces', 'Sentences, paragraphs and lines', 'Reading and speaking time', 'Works with Urdu and other scripts'] };
  const SEG = typeof Intl !== 'undefined' && Intl.Segmenter ? new Intl.Segmenter('en', { granularity: 'grapheme' }) : null;
  /** Characters as a reader sees them: an emoji with skin tone or a letter with its accent marks counts once. */
  function chars(t) { return SEG ? [...SEG.segment(t)].length : [...t].length; }
  // A word is letters, marks (Urdu zer/zabar, Hindi matras) and digits, joined by ' ’ - or zero-width joiners;
  // digits may be joined by , or . so 1,250 and 3.5 count as one word each.
  const WORD = /[\p{L}\p{M}\p{N}]+(?:(?:['’\-\u200c\u200d]|(?<=\p{N})[.,](?=\p{N}))[\p{L}\p{M}\p{N}]+)*/gu;
  function count(text, readWpm, speakWpm) {
    const t = String(text || '').replace(/\r\n?/g, '\n');
    const words = t.match(WORD) || [];
    // A sentence ends at . ! ? or the Urdu/Arabic marks ۔ ؟, optionally followed by a closing quote or bracket, then a space or the end.
    const sentences = t.split(/[.!?؟۔…]+["'”’»)\]]*(?=\s|$)/u).filter(s => /[\p{L}\p{N}]/u.test(s)).length;
    const paragraphs = t.split(/\n\s*\n/).filter(p => p.trim()).length;
    return {
      words: words.length, chars: chars(t), charsNoSpace: chars(t.replace(/\s/g, '')),
      sentences, paragraphs, lines: t ? t.replace(/\n$/, '').split('\n').length : 0,
      readMin: words.length / readWpm, speakMin: words.length / speakWpm,
      avgWord: words.length ? L.sum(words.map(w => chars(w))) / words.length : 0
    };
  }
  /** A whole number typed in decimal digits; blank means the labelled default. */
  function speed(value, fallback, label, max) {
    const s = String(value === undefined || value === null ? '' : value).trim();
    if (s === '') return fallback;
    if (!/^\d+(\.\d+)?$/.test(s)) L.fail(`Enter a valid number for ${label}.`);
    return L.num(s, label, { min: 50, max });
  }
  function mins(m) { if (m < 1 / 60) return '0 sec'; const s = Math.round(m * 60); return s < 60 ? s + ' sec' : Math.floor(s / 60) + ' min ' + (s % 60) + ' sec'; }
  const spec = {
    inputs: [
      { id: 'text', label: 'Your text', type: 'textarea', value: 'Paste or type your text here. It is counted as you type.\n\nReading time assumes 230 words per minute.' },
      { id: 'read', label: 'Reading speed (words per minute)', type: 'number', value: '230' },
      { id: 'speak', label: 'Speaking speed (words per minute)', type: 'number', value: '140' }
    ],
    compute(v) {
      if (String(v.text || '').length > 2000000) L.fail('Text is too long: paste at most 2 million characters.');
      const rw = speed(v.read, 230, 'Reading speed', 2000);
      const sw = speed(v.speak, 140, 'Speaking speed', 500);
      const c = count(v.text, rw, sw);
      return { items: [
        { label: 'Words', value: L.fmt(c.words, 0) }, { label: 'Characters', value: L.fmt(c.chars, 0) },
        { label: 'Characters without spaces', value: L.fmt(c.charsNoSpace, 0) }, { label: 'Sentences', value: String(c.sentences) },
        { label: 'Paragraphs', value: String(c.paragraphs) }, { label: 'Lines', value: String(c.lines) },
        { label: 'Reading time', value: mins(c.readMin) }, { label: 'Speaking time', value: mins(c.speakMin) },
        { label: 'Average word length', value: L.fmt(c.avgWord, 1) + ' characters' }
      ], note: 'Sentences are counted at . ! ? ۔ and ؟ followed by a space, so abbreviations such as "Dr. Ali" add an extra sentence. Reading time is words ÷ reading speed; 230 words a minute is a typical adult silent-reading speed, 140 a comfortable speaking pace.' };
    }
  };
  return { meta, spec, count };
});
