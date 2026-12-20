(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'paragraph-counter', name: 'Paragraph Counter', tagline: 'Count paragraphs and average sentence length',
    features: ['Paragraphs split at blank lines, or at every line break', 'Sentences, words and average sentence length for the whole text and for each paragraph',
      'Flags long sentences and long paragraphs', 'Knows common abbreviations (Dr., Mr., e.g.) and decimals like 3.5, plus the Urdu full stop ۔ and question mark ؟'] };

  const ABBR = new Set(['mr', 'mrs', 'ms', 'dr', 'prof', 'sr', 'jr', 'st', 'vs', 'etc', 'e.g', 'i.e', 'approx', 'dept', 'govt', 'pvt', 'ltd', 'inc', 'a.m', 'p.m']);
  const NUM_ABBR = new Set(['no', 'p', 'pp', 'fig', 'vol']); // only before a number: No. 5, p. 12
  const wordCount = s => s.split(/\s+/).filter(w => /[\p{L}\p{N}]/u.test(w)).length;

  /** Sentences of one paragraph. A piece with words but no end mark still counts as one sentence. */
  function sentences(par) {
    const out = [];
    const re = /[.!?…۔؟]+["'”’)\]]*(?=\s|$)/gu;
    let start = 0, m;
    while ((m = re.exec(par)) !== null) {
      const end = m.index + m[0].length;
      if (m[0][0] === '.' && m[0].length === 1) {
        const before = par.slice(start, m.index).split(/\s+/).pop() || '';
        const w = before.replace(/^["'“‘(\[]+/, '').toLowerCase();
        if (ABBR.has(w) || (NUM_ABBR.has(w) && /^\s+\d/.test(par.slice(end))) || /^\p{Lu}$/u.test(before.replace(/^["'“‘(\[]+/, ''))) continue; // Dr. / initials like "A. Khan"
      }
      const s = par.slice(start, end).trim();
      if (wordCount(s)) out.push(s);
      start = end;
    }
    const rest = par.slice(start).trim();
    if (wordCount(rest)) out.push(rest);
    return out;
  }

  function paragraphs(text, eachLine) {
    const t = String(text).replace(/\r\n?/g, '\n');
    return (eachLine ? t.split('\n') : t.split(/\n[ \t ]*\n/)).map(p => p.trim()).filter(p => wordCount(p) > 0);
  }

  function analyse(text, eachLine, longAt) {
    const pars = paragraphs(text, eachLine).map((p, i) => {
      const ss = sentences(p);
      const lens = ss.map(wordCount);
      const words = L.sum(lens);
      return { n: i + 1, text: p, sentences: ss.length, words, avg: words / ss.length, longest: Math.max(...lens), long: lens.filter(x => x > longAt).length };
    });
    const sent = L.sum(pars.map(p => p.sentences)), words = L.sum(pars.map(p => p.words));
    return { pars, sentences: sent, words, avg: sent ? words / sent : 0, long: L.sum(pars.map(p => p.long)) };
  }

  function preview(s) { const w = s.split(/\s+/); return w.slice(0, 6).join(' ') + (w.length > 6 ? ' …' : ''); }

  const spec = {
    inputs: [
      { id: 'text', label: 'Text', type: 'textarea', rows: 10, wide: true,
        value: 'Our shop opens at 9 a.m. on weekdays. Orders placed before noon are delivered the same day!\n\nDr. Sana Iqbal will answer questions about the new prices. Is the 2.5 kg pack still available? Yes, until Friday.\n\nThank you for your patience' },
      { id: 'split', label: 'A new paragraph starts at', type: 'select', value: 'blank', options: [{ value: 'blank', label: 'A blank line' }, { value: 'line', label: 'Every line break' }] },
      { id: 'longAt', label: 'Call a sentence long above (words)', type: 'number', value: '25' },
      { id: 'longPar', label: 'Call a paragraph long above (sentences)', type: 'number', value: '6' }
    ],
    compute(v) {
      const text = String(v.text || '');
      if (text.length > 1000000) L.fail('Paste at most 1,000,000 characters.');
      const longAt = L.num(v.longAt, 'Long sentence limit', { integer: true, min: 5, max: 200 });
      const longPar = L.num(v.longPar, 'Long paragraph limit', { integer: true, min: 1, max: 100 });
      if (!Object.hasOwn({ blank: 1, line: 1 }, v.split || 'blank')) L.fail('Choose where paragraphs start.');
      const a = analyse(text, v.split === 'line', longAt);
      if (!a.pars.length) L.fail('Type or paste some text with at least one word.');
      const longPars = a.pars.filter(p => p.sentences > longPar).length;
      return {
        items: [
          { label: 'Paragraphs', value: L.fmt(a.pars.length, 0) },
          { label: 'Sentences', value: L.fmt(a.sentences, 0) },
          { label: 'Words', value: L.fmt(a.words, 0) },
          { label: 'Average sentence length', value: L.fmtSmart(a.avg, 1) + ' words' },
          { label: 'Average paragraph', value: `${L.fmtSmart(a.sentences / a.pars.length, 1)} sentences, ${L.fmtSmart(a.words / a.pars.length, 1)} words` },
          { label: `Sentences over ${longAt} words`, value: L.fmt(a.long, 0) },
          { label: `Paragraphs over ${longPar} sentences`, value: L.fmt(longPars, 0) }
        ],
        table: { caption: 'Each paragraph', columns: ['#', 'Starts with', 'Sentences', 'Words', 'Avg words per sentence', 'Longest sentence (words)'],
          rows: a.pars.map(p => [p.n, preview(p.text), p.sentences, p.words, L.fmtSmart(p.avg, 1), p.longest + (p.long ? ' (long)' : '')]) },
        bars: a.pars.length <= 30 ? a.pars.map(p => ({ label: 'Paragraph ' + p.n, value: p.words, display: p.words + ' words' })) : undefined,
        note: 'Many style guides suggest an average of 15 to 20 words per sentence for easy reading. Sentence splitting is automatic and can miss unusual abbreviations.'
      };
    }
  };
  return { meta, spec, sentences, paragraphs, analyse };
});
