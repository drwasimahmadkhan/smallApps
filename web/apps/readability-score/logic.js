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
    // Silent endings: -es after most consonants (makes) but not after s, x, z, c, g, h (boxes, pages);
    // -ed except after t or d (jumped, but wanted); a final silent e (make, but not table).
    // After a vowel the e of -le and -les is silent too (file, whole), unlike in table and simple.
    w = w.replace(/eau/g, 'o').replace(/([aeiouy]l)es?$/, '$1').replace(/(?:[^laeiouysxzcgh]es|(?<![td])ed|[^laeiouy]e)$/, '').replace(/^y/, '');
    const m = w.match(/[aeiouy]{1,2}/g);
    return Math.max(1, m ? m.length : 1);
  }
  function sentences(text) {
    // Paragraph breaks (blank lines) always end a sentence, so headings and list items
    // without a full stop are not glued to the next sentence. Single line breaks are
    // treated as spaces because pasted text is often hard-wrapped.
    return String(text).split(/\n[ \t]*\n/).flatMap(p => p.replace(/\s+/g, ' ').split(/(?<=[.!?])\s+(?=[A-Z0-9"'(])/)).map(s => s.trim()).filter(s => /[A-Za-z]/.test(s));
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
    const letters = ws.reduce((a, w) => a + w.replace(/[^A-Za-z0-9]/g, '').length, 0);
    const fog = 0.4 * (wps + 100 * complex / ws.length);
    const ari = 4.71 * letters / ws.length + 0.5 * wps - 21.43;
    return { sents, words: ws.length, syl, wps, ease, grade, complex, fog, ari };
  }
  function label(ease) {
    if (ease >= 90) return 'Very easy (age 11)'; if (ease >= 80) return 'Easy'; if (ease >= 70) return 'Fairly easy'; if (ease >= 60) return 'Plain English (age 13-15)';
    if (ease >= 50) return 'Fairly difficult'; if (ease >= 30) return 'Difficult (university)'; return 'Very difficult (specialist)';
  }
  const spec = {
    inputs: [
      { id: 'text', label: 'English text', type: 'textarea', value: 'The cat sat on the mat. It was happy. Comprehensive organisational restructuring necessitates considerable deliberation regarding stakeholder communication.' },
      { id: 'audience', label: 'Written for', type: 'select', value: '60', options: [{ value: '60', label: 'The general public (ease 60+)' }, { value: '80', label: 'Children or learners (ease 80+)' }, { value: '50', label: 'Professionals (ease 50+)' }, { value: '30', label: 'Specialists (ease 30+)' }] }
    ],
    compute(v) {
      const target = L.num(v.audience || '60', 'Audience', { min: 0, max: 100 });
      if (String(v.text || '').length > 2000000) L.fail('The text is too long (over 2,000,000 characters).');
      const r = analyse(v.text);
      const long = r.sents.map(s => [s, words(s).length]).filter(x => x[1] > 20).sort((a, b) => b[1] - a[1]).slice(0, 5);
      return {
        items: [{ label: 'Reading ease', value: `${L.fmt(Math.max(0, Math.min(100, r.ease)), 0)} · ${label(r.ease)}`, highlight: true },
          { label: 'School grade level', value: L.fmt(Math.max(0, r.grade), 1) },
          { label: 'Words per sentence', value: L.fmt(r.wps, 1) }, { label: 'Words', value: String(r.words) },
          { label: 'Sentences', value: String(r.sents.length) }, { label: 'Long words (3+ syllables)', value: L.pct(r.complex * 100 / r.words, 0) },
          { label: 'Gunning Fog index', value: L.fmt(r.fog, 1) }, { label: 'Automated Readability Index', value: L.fmt(Math.max(0, r.ari), 1) },
          { label: 'For your readers', value: r.ease >= target ? 'Easy enough' : `Too hard: aim for ${target}+` }],
        bars: [{ label: 'Ease', value: Math.max(0, Math.min(100, r.ease)), max: 100 }],
        table: long.length ? { caption: 'Sentences over 20 words', columns: ['Sentence', 'Words'], rows: long } : undefined,
        note: 'Grades are US school years. Shorter sentences and everyday words raise the ease score. Syllables are estimated, so scores can differ slightly from other tools.'
      };
    }
  };
  return { meta, spec, syllables, analyse, sentences };
});
