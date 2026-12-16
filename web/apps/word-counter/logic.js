(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'word-counter', name: 'Word Counter', tagline: 'Words, characters, sentences and reading time',
    features: ['Words, characters with and without spaces', 'Sentences, paragraphs and lines', 'Reading and speaking time', 'Works with Urdu and other scripts'] };
  function count(text, readWpm, speakWpm) {
    const t = String(text || '');
    const words = (t.match(/[\p{L}\p{N}]+(?:['’\-][\p{L}\p{N}]+)*/gu) || []);
    const sentences = t.split(/[.!?؟۔]+(?=\s|$)/u).filter(s => /[\p{L}\p{N}]/u.test(s)).length;
    const paragraphs = t.split(/\n\s*\n/).filter(p => p.trim()).length;
    return {
      words: words.length, chars: [...t].length, charsNoSpace: [...t.replace(/\s/g, '')].length,
      sentences, paragraphs, lines: t ? t.split(/\r?\n/).length : 0,
      readMin: words.length / (readWpm || 230), speakMin: words.length / (speakWpm || 140),
      avgWord: words.length ? L.sum(words.map(w => [...w].length)) / words.length : 0
    };
  }
  function mins(m) { if (m < 1 / 60) return '0 sec'; const s = Math.round(m * 60); return s < 60 ? s + ' sec' : Math.floor(s / 60) + ' min ' + (s % 60) + ' sec'; }
  const spec = {
    inputs: [
      { id: 'text', label: 'Your text', type: 'textarea', value: 'Paste or type your text here. It is counted as you type.\n\nReading time assumes 230 words per minute.' },
      { id: 'read', label: 'Reading speed (words per minute)', type: 'number', value: '230' },
      { id: 'speak', label: 'Speaking speed (words per minute)', type: 'number', value: '140' }
    ],
    compute(v) {
      const rw = L.num(v.read || '230', 'Reading speed', { min: 50, max: 2000 });
      const sw = L.num(v.speak || '140', 'Speaking speed', { min: 50, max: 500 });
      const c = count(v.text, rw, sw);
      return { items: [
        { label: 'Words', value: L.fmt(c.words, 0) }, { label: 'Characters', value: L.fmt(c.chars, 0) },
        { label: 'Characters without spaces', value: L.fmt(c.charsNoSpace, 0) }, { label: 'Sentences', value: String(c.sentences) },
        { label: 'Paragraphs', value: String(c.paragraphs) }, { label: 'Lines', value: String(c.lines) },
        { label: 'Reading time', value: mins(c.readMin) }, { label: 'Speaking time', value: mins(c.speakMin) },
        { label: 'Average word length', value: L.fmt(c.avgWord, 1) + ' letters' }
      ] };
    }
  };
  return { meta, spec, count };
});
