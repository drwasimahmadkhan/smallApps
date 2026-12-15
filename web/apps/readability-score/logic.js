(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'readability-score', name: 'Readability Score', tagline: 'Flesch reading ease and grade level of your text',
    features: ['Flesch Reading Ease and Flesch-Kincaid grade', 'Longest sentences listed so you can shorten them', 'Average words per sentence', 'For English text'] };
  function syllables(word) {
    let w = word.toLowerCase().replace(/[^a-z]/g, '');
    if (!w) return 0;
    if (w.length <= 3) return 1;
    w = w.replace(/eau/g, 'o').replace(/(?:[^laeiouy]es|ed|[^laeiouy]e)$/, '').replace(/^y/, '');
    const m = w.match(/[aeiouy]{1,2}/g);
    return Math.max(1, m ? m.length : 1);
  }
  function sentences(text) {
    return String(text).replace(/\s+/g, ' ').split(/(?<=[.!?])\s+(?=[A-Z0-9"'(])|\n/).map(s => s.trim()).filter(s => /[A-Za-z]/.test(s));
  }
  function words(text) { return String(text).match(/[A-Za-z]+(?:['’-][A-Za-z]+)*|\d+(?:[.,]\d+)*/g) || []; }
  function analyse(text) {
    const sents = sentences(text), ws = words(text);
    if (ws.length < 3 || !sents.length) L.fail('Paste at least one full English sentence.');
    const syl = ws.reduce((a, w) => a + (/^\d/.test(w) ? 1 : syllables(w)), 0);
    const wps = ws.length / sents.length, spw = syl / ws.length;
    const ease = 206.835 - 1.015 * wps - 84.6 * spw;
    const grade = 0.39 * wps + 11.8 * spw - 15.59;
    const complex = ws.filter(w => syllables(w) >= 3).length;
    return { sents, words: ws.length, syl, wps, ease, grade, complex };
  }
  function label(ease) {
    if (ease >= 90) return 'Very easy (age 11)'; if (ease >= 80) return 'Easy'; if (ease >= 70) return 'Fairly easy'; if (ease >= 60) return 'Plain English (age 13-15)';
    if (ease >= 50) return 'Fairly difficult'; if (ease >= 30) return 'Difficult (university)'; return 'Very difficult (specialist)';
  }
  const spec = {
    inputs: [{ id: 'text', label: 'English text', type: 'textarea', value: 'The cat sat on the mat. It was happy. Comprehensive organisational restructuring necessitates considerable deliberation regarding stakeholder communication.' }],
    compute(v) {
      const r = analyse(v.text);
      const long = r.sents.map(s => [s, words(s).length]).filter(x => x[1] > 20).sort((a, b) => b[1] - a[1]).slice(0, 5);
      return {
        items: [{ label: 'Reading ease', value: `${L.fmt(Math.max(0, Math.min(100, r.ease)), 0)} · ${label(r.ease)}`, highlight: true },
          { label: 'School grade level', value: L.fmt(Math.max(0, r.grade), 1) },
          { label: 'Words per sentence', value: L.fmt(r.wps, 1) }, { label: 'Words', value: String(r.words) },
          { label: 'Sentences', value: String(r.sents.length) }, { label: 'Long words (3+ syllables)', value: L.pct(r.complex * 100 / r.words, 0) }],
        bars: [{ label: 'Ease', value: Math.max(0, Math.min(100, r.ease)), max: 100 }],
        table: long.length ? { caption: 'Sentences over 20 words', columns: ['Sentence', 'Words'], rows: long } : undefined,
        note: 'Aim for 60+ for the general public. Shorter sentences and everyday words raise the score.'
      };
    }
  };
  return { meta, spec, syllables, analyse, sentences };
});
