(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'text-summarizer-extractive', name: 'Text Summarizer (extractive)', tagline: 'Pick key sentences from a long text',
    features: ['Keeps the sentences that use the text\'s most frequent words: nothing is rewritten or made up', 'Choose how many sentences to keep, in original order or by importance',
      'Shows every sentence\'s score so you can see why it was picked', 'Runs offline in your browser; best for English news, reports and articles'] };

  const STOP = new Set(('a about above after again against all am an and any are as at be because been before being below between both but by can could did do does doing ' +
    'down during each few for from further had has have having he her here hers herself him himself his how i if in into is it its itself just me more most my myself no nor ' +
    'not now of off on once only or other our ours ourselves out over own same she should so some such than that the their theirs them themselves then there these they this ' +
    'those through to too under until up very was we were what when where which while who whom why will with would you your yours yourself yourselves also may might must ' +
    'shall us said says one two many much like get got make made us yet however').split(' '));
  const ABBR = new Set(['mr', 'mrs', 'ms', 'dr', 'prof', 'sr', 'jr', 'st', 'vs', 'etc', 'e.g', 'i.e', 'approx', 'govt', 'pvt', 'ltd', 'inc', 'a.m', 'p.m']);

  function splitSentences(text) {
    const out = [];
    for (const par of String(text).replace(/\r\n?/g, '\n').split(/\n\s*\n/)) {
      const re = /[.!?…۔؟]+["'”’)\]]*(?=\s|$)/gu;
      let start = 0, m;
      while ((m = re.exec(par)) !== null) {
        const end = m.index + m[0].length;
        if (m[0] === '.') {
          const before = (par.slice(start, m.index).split(/\s+/).pop() || '').replace(/^["'“‘(\[]+/, '');
          if (ABBR.has(before.toLowerCase()) || /^\p{Lu}$/u.test(before)) continue;
        }
        const s = par.slice(start, end).replace(/\s+/g, ' ').trim();
        if (/[\p{L}\p{N}]/u.test(s)) out.push(s);
        start = end;
      }
      const rest = par.slice(start).replace(/\s+/g, ' ').trim();
      if (/[\p{L}\p{N}]/u.test(rest)) out.push(rest);
    }
    return out;
  }

  const words = s => (s.toLowerCase().match(/[\p{L}\p{N}]+(?:['’][\p{L}]+)*/gu) || []).map(w => w.replace(/['’]s$/, ''));
  const content = (s, stop) => words(s).filter(w => w.length > 1 && !stop.has(w) && !/^\d+$/.test(w));

  /**
   * Word weight = its count / the count of the most frequent content word.
   * Sentence score = sum of its content-word weights / sqrt(number of content words),
   * so long sentences do not win just by being long. Ties keep the earlier sentence.
   */
  function summarize(text, keep, extraStop) {
    const stop = new Set([...STOP, ...extraStop]);
    const sents = splitSentences(text);
    const freq = new Map();
    for (const s of sents) for (const w of content(s, stop)) freq.set(w, (freq.get(w) || 0) + 1);
    const max = Math.max(0, ...freq.values());
    const scored = sents.map((s, i) => {
      const cw = content(s, stop);
      const score = cw.length && max ? L.sum(cw.map(w => freq.get(w) / max)) / Math.sqrt(cw.length) : 0;
      return { i, s, score, words: words(s).length };
    });
    const ranked = scored.slice().sort((a, b) => b.score - a.score || a.i - b.i);
    ranked.forEach((x, r) => { x.rank = r + 1; });
    const picked = new Set(ranked.slice(0, keep).map(x => x.i));
    const top = [...freq.entries()].sort((a, b) => b[1] - a[1] || (a[0] < b[0] ? -1 : 1)).slice(0, 8);
    return { sents: scored, ranked, picked, top };
  }

  const spec = {
    inputs: [
      { id: 'text', label: 'Long text', type: 'textarea', rows: 10, wide: true,
        value: 'Solar panels are becoming common on rooftops in Pakistan. Rising electricity bills have pushed many families to look at solar panels as a way to cut costs. ' +
          'A typical home system uses panels, an inverter and sometimes batteries. Net metering lets a home sell extra electricity back to the grid. ' +
          'My neighbour also bought a new car last month. Installers say the cost of panels has fallen sharply, so a system can now pay for itself in a few years of lower bills. ' +
          'Buyers should still check the inverter warranty and the installer\'s record.' },
      { id: 'keep', label: 'Sentences to keep', type: 'number', value: '3' },
      { id: 'order', label: 'Show the kept sentences', type: 'select', value: 'original', options: [{ value: 'original', label: 'In their original order' }, { value: 'score', label: 'Most important first' }] },
      { id: 'ignore', label: 'Extra words to ignore (comma separated, optional)', type: 'text', value: '', placeholder: 'e.g. company, report' }
    ],
    compute(v) {
      const text = String(v.text || '');
      if (text.length > 500000) L.fail('Paste at most 500,000 characters.');
      const keep = L.num(v.keep, 'Sentences to keep', { integer: true, min: 1, max: 200 });
      if (!Object.hasOwn({ original: 1, score: 1 }, v.order || 'original')) L.fail('Choose how to order the summary.');
      const extra = String(v.ignore || '').split(',').map(w => w.trim().toLowerCase()).filter(Boolean);
      const r = summarize(text, keep, extra);
      if (!r.sents.length) L.fail('Paste some text with at least one sentence.');
      if (r.sents.length < 2) L.fail('The text has only one sentence, so there is nothing to pick from.');
      const kept = (v.order === 'score' ? r.ranked : r.sents).filter(x => r.picked.has(x.i));
      const before = L.sum(r.sents.map(x => x.words)), after = L.sum(kept.map(x => x.words));
      return {
        items: [
          { label: 'Sentences kept', value: `${kept.length} of ${r.sents.length}` },
          { label: 'Words', value: `${L.fmt(before, 0)} → ${L.fmt(after, 0)}` },
          { label: 'Shorter by', value: before ? L.fmt((1 - after / before) * 100, 0) + '%' : '0%' },
          { label: 'Key words', value: r.top.map(([w, n]) => `${w} (${n})`).join(', ') || '—' }
        ],
        text: kept.map(x => x.s).join(v.order === 'score' ? '\n' : ' '), filename: 'summary.txt',
        table: { caption: 'Every sentence, by position', columns: ['#', 'Score', 'Rank', 'Kept', 'Sentence'],
          rows: r.sents.map(x => [x.i + 1, L.fmt(x.score, 2), x.rank, r.picked.has(x.i) ? 'Yes' : '', x.s.length > 120 ? x.s.slice(0, 117) + '…' : x.s]) },
        note: keep >= r.sents.length ? 'You asked for as many sentences as the text has, so nothing was left out.' : 'Picks sentences by word frequency. It does not understand meaning, so read the summary before you rely on it.'
      };
    }
  };
  return { meta, spec, summarize, splitSentences };
});
