(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'text-statistics-report', name: 'Text Statistics Report', tagline: 'Full text report with charts',
    features: ['Words, unique words, characters, sentences and paragraphs in one report', 'Reading and speaking time at speeds you can change',
      'Flesch reading ease and grade level for English text', 'Charts of sentence lengths, word lengths and the most used words', 'Works with Urdu text too; download the report as text'] };

  const SEG = typeof Intl !== 'undefined' && Intl.Segmenter ? new Intl.Segmenter('en', { granularity: 'grapheme' }) : null;
  const chars = t => (SEG ? [...SEG.segment(t)].length : [...t].length);
  const WORD = /[\p{L}\p{M}\p{N}]+(?:(?:['’\-\u200c\u200d]|(?<=\p{N})[.,](?=\p{N}))[\p{L}\p{M}\p{N}]+)*/gu;
  const STOP = new Set(('a an the and or but if of to in on at by for with from as is are was were be been being it its this that these those i you he she we they me him her us them my your his our their ' +
    'not no so do does did have has had will would can could should may might there here what which who whom when where why how all any some than then also just very into about over out up ' +
    'کا کی کے ہے ہیں میں اور سے کو نے یہ وہ تو بھی تھا تھی تھے ہو ایک پر لیے کیا').split(' '));

  /**
   * English syllables by the usual vowel-group rule: drop a silent final e (not -le, -les),
   * a final -ed unless after t or d, a final -es unless after s, x, z, ch or sh, and a
   * leading y; then count groups of vowels (a e i o u y). An estimate, as every such count is.
   */
  function syllables(word) {
    let w = word.toLowerCase().replace(/[^a-z]/g, '');
    if (!w) return 0;
    if (w.length <= 3) return 1;
    w = w.replace(/([^aeiouy])les$/, '$1le').replace(/(?<![td])ed$/, '').replace(/(?<!(?:[sxz]|ch|sh))es$/, '').replace(/([^aeiouyl])e$/, '$1').replace(/^y/, '');
    const g = w.match(/[aeiouy]+/g);
    return Math.max(1, g ? g.length : 0);
  }

  function sentences(t) {
    return t.split(/[.!?؟۔…]+["'”’»)\]]*(?=\s|$)/u).map(s => s.trim()).filter(s => /[\p{L}\p{N}]/u.test(s));
  }

  function band(score) {
    if (score >= 90) return 'very easy';
    if (score >= 80) return 'easy';
    if (score >= 70) return 'fairly easy';
    if (score >= 60) return 'plain English';
    if (score >= 50) return 'fairly hard';
    if (score >= 30) return 'hard';
    return 'very hard';
  }

  function analyse(text, skipCommon) {
    const t = String(text === undefined || text === null ? '' : text).replace(/\r\n?/g, '\n');
    const words = t.match(WORD) || [];
    const sents = sentences(t);
    const sentWords = sents.map(s => (s.match(WORD) || []).length).filter(n => n > 0);
    const letters = (t.match(/\p{L}/gu) || []);
    const latin = letters.filter(c => /[A-Za-z]/.test(c)).length;
    const lower = words.map(w => w.toLowerCase());
    const counts = new Map();
    for (const w of lower) if (!/^\p{N}/u.test(w) && !(skipCommon && STOP.has(w))) counts.set(w, (counts.get(w) || 0) + 1);
    const top = [...counts].sort((a, b) => b[1] - a[1] || (a[0] < b[0] ? -1 : 1)).slice(0, 10);
    const english = words.length > 0 && latin / letters.length >= 0.5;
    let flesch = null;
    if (english && sentWords.length) {
      const latinWords = words.filter(w => /[A-Za-z]/.test(w));
      const syl = L.sum(latinWords.map(w => (/^\p{N}/u.test(w) ? 1 : syllables(w))));
      const wps = words.length / sentWords.length, spw = syl / latinWords.length;
      flesch = { ease: 206.835 - 1.015 * wps - 84.6 * spw, grade: 0.39 * wps + 11.8 * spw - 15.59, syl };
    }
    let longest = null;
    sents.forEach((s, i) => { const n = (s.match(WORD) || []).length; if (!longest || n > longest.words) longest = { words: n, text: s, i }; });
    const lens = words.map(w => chars(w));
    return {
      words: words.length, unique: new Set(lower).size, chars: chars(t), charsNoSpace: chars(t.replace(/\s/g, '')),
      sentences: sentWords.length, paragraphs: t.split(/\n\s*\n/).filter(p => /[\p{L}\p{N}]/u.test(p)).length,
      sentWords, lens, top, flesch, longest, english
    };
  }

  function speed(value, fallback, label, max) {
    const s = String(value === undefined || value === null ? '' : value).trim();
    if (s === '') return fallback;
    return L.num(s, label, { min: 50, max });
  }
  const time = m => { const s = Math.round(m * 60); return s < 60 ? `${s} sec` : `${Math.floor(s / 60)} min ${s % 60} sec`; };

  const spec = {
    inputs: [
      { id: 'text', label: 'Your text', type: 'textarea', rows: 10, wide: true,
        value: 'Our shop opens at nine. We sell fresh bread, cakes and biscuits every day.\n\nOn Fridays we bake a special batch of naan khatai for our regular customers, so come early. Orders for weddings and parties can be booked by phone at least three days in advance.' },
      { id: 'read', label: 'Reading speed (words per minute)', type: 'number', value: '238', help: '238 is an average adult reading silently.' },
      { id: 'speak', label: 'Speaking speed (words per minute)', type: 'number', value: '150' },
      { id: 'skip', label: 'Leave common words (the, and, ہے, کا …) out of the top words', type: 'checkbox', value: true }
    ],
    compute(v) {
      const raw = String(v.text === undefined || v.text === null ? '' : v.text);
      if (raw.length > 1000000) L.fail('The text is too long: paste at most 1 million characters.');
      const rw = speed(v.read, 238, 'Reading speed', 1500), sw = speed(v.speak, 150, 'Speaking speed', 400);
      const a = analyse(raw, v.skip !== false);
      if (!a.words) L.fail('Paste or type some text to analyse.');
      const avgS = a.sentences ? a.words / a.sentences : a.words;
      const items = [
        { label: 'Words', value: `${L.fmt(a.words, 0)} (${L.fmt(a.unique, 0)} different, ${L.pct(a.unique / a.words * 100, 0)})` },
        { label: 'Characters', value: `${L.fmt(a.chars, 0)} (${L.fmt(a.charsNoSpace, 0)} without spaces)` },
        { label: 'Sentences and paragraphs', value: `${a.sentences} sentence${a.sentences === 1 ? '' : 's'}, ${a.paragraphs} paragraph${a.paragraphs === 1 ? '' : 's'}` },
        { label: 'Average sentence', value: `${L.fmt(avgS, 1)} words` + (avgS > 25 ? ' (long: aim for 15 to 20)' : '') },
        { label: 'Average word', value: `${L.fmt(L.sum(a.lens) / a.words, 1)} characters` },
        { label: 'Reading time', value: time(a.words / rw) }, { label: 'Speaking time', value: time(a.words / sw) },
        { label: 'Reading ease (Flesch)', value: a.flesch ? `${L.fmt(a.flesch.ease, 1)}: ${band(a.flesch.ease)}` : 'Only for English text' },
        { label: 'Grade level (Flesch-Kincaid)', value: a.flesch ? (a.flesch.grade < 1 ? 'below grade 1' : `grade ${L.fmt(a.flesch.grade, 1)}`) : 'Only for English text' }
      ];
      if (a.longest && a.sentences > 1) items.push({ label: 'Longest sentence', value: `${a.longest.words} words: "${a.longest.text.length > 70 ? a.longest.text.slice(0, 67) + '…' : a.longest.text}"` });
      const buckets = [['1-10', 1, 10], ['11-20', 11, 20], ['21-30', 21, 30], ['31+', 31, Infinity]];
      const sb = buckets.map(([l, lo, hi]) => ({ label: `Sentences of ${l} words`, n: a.sentWords.filter(n => n >= lo && n <= hi).length }));
      const wb = [['1-3', 1, 3], ['4-6', 4, 6], ['7-9', 7, 9], ['10+', 10, Infinity]].map(([l, lo, hi]) => ({ label: `Words of ${l} characters`, n: a.lens.filter(n => n >= lo && n <= hi).length }));
      const total = (arr) => L.sum(arr.map(x => x.n)) || 1;
      const bars = [].concat(
        sb.map(x => ({ label: x.label, value: x.n / total(sb) * 100, max: 100, display: `${x.n} (${L.pct(x.n / total(sb) * 100, 0)})` })),
        wb.map(x => ({ label: x.label, value: x.n / total(wb) * 100, max: 100, display: `${x.n} (${L.pct(x.n / total(wb) * 100, 0)})` })),
        a.top.slice(0, 5).map(([w, n]) => ({ label: `"${w}"`, value: n, max: a.top[0][1], display: `${n} time${n === 1 ? '' : 's'}` })));
      const report = ['TEXT STATISTICS REPORT', ''].concat(items.map(i => `${i.label}: ${i.value}`), ['', 'Sentence lengths'], sb.map(x => `  ${x.label}: ${x.n}`),
        ['', 'Most used words'], a.top.map(([w, n], i) => `  ${i + 1}. ${w} (${n})`)).join('\n');
      return {
        items, bars,
        table: { caption: 'Most used words', columns: ['#', 'Word', 'Times', 'Share of all words'], rows: a.top.map(([w, n], i) => [i + 1, w, n, L.pct(n / a.words * 100, 1)]) },
        text: report, filename: 'text-report.txt',
        note: a.english ? 'Syllables are counted by a spelling rule, so reading ease and grade are close estimates. Reading ease: 60 to 70 is plain English; higher is easier.' : 'Reading ease formulas are made for English, so they are left out for this text.'
      };
    }
  };
  return { meta, spec, syllables, analyse, sentences, band };
});
