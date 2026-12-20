(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'headline-analyzer',
    name: 'Headline Analyzer',
    tagline: 'Score headlines for length and power words',
    features: ['Scores each headline out of 100 with a clear breakdown: length, word count, power words, numbers, hook and style',
      'Flags headlines that search results or social feeds may cut off', 'Compare many headlines at once and see the strongest',
      'Add your own power words; plain suggestions for each headline']
  };
  // Words copywriters commonly use to grab attention. A rule of thumb, not a guarantee.
  const POWER = ['amazing', 'avoid', 'best', 'boost', 'breakthrough', 'cheap', 'complete', 'definitive', 'discover', 'easy', 'effective', 'effortless',
    'essential', 'exclusive', 'expert', 'fast', 'free', 'guaranteed', 'guide', 'hacks', 'hidden', 'huge', 'important', 'incredible', 'instantly',
    'latest', 'lessons', 'little-known', 'mistakes', 'must', 'never', 'new', 'now', 'powerful', 'proven', 'quick', 'quickly', 'remarkable', 'revealed',
    'save', 'secret', 'secrets', 'shocking', 'simple', 'smart', 'stop', 'stunning', 'surprising', 'tips', 'today', 'top', 'tricks', 'truth', 'ultimate',
    'unbelievable', 'unique', 'urgent', 'warning', 'worst', 'step-by-step', 'beginner', 'beginners', 'checklist', 'fix', 'instant', 'mistake', 'trick', 'tip'];
  const HOOK = /^(how|why|what|when|where|who|which)\b/i;
  const MAX_LINES = 200, MAX_LEN = 300;

  // L.num also reads 0x/0b/0o forms; only plain decimal numbers are accepted here.
  function num(value, label, opts) {
    const s = String(value === undefined || value === null ? '' : value).trim().replace(/,/g, '');
    if (s !== '' && !/^[+-]?(\d+\.?\d*|\.\d+)(e[+-]?\d+)?$/i.test(s)) L.fail(`Enter a valid number for ${label}.`);
    return L.num(value, label, opts);
  }

  function analyse(h, o) {
    const opts = Object.assign({ min: 40, max: 60, extra: [] }, o);
    const power = new Set(POWER.concat(opts.extra));
    const chars = Array.from(h).length;
    const words = h.match(/[\p{L}\p{M}\p{N}]+(?:['’-][\p{L}\p{M}\p{N}]+)*/gu) || [];
    const found = [...new Set(words.map(w => w.toLowerCase()).filter(w => power.has(w)))];
    const d = chars < opts.min ? opts.min - chars : chars > opts.max ? chars - opts.max : 0;
    const wd = words.length < 6 ? 6 - words.length : words.length > 12 ? words.length - 12 : 0;
    const shouting = words.some(w => w.length > 3 && w === w.toUpperCase() && w !== w.toLowerCase()) || /[!?]{2,}/.test(h);
    const parts = {
      length: Math.max(0, 30 - d),
      words: Math.max(0, 20 - 4 * wd),
      power: found.length >= 3 ? 25 : found.length * 10,
      number: /\p{N}/u.test(h) ? 10 : 0,
      hook: HOOK.test(h.trim()) || /\?\s*$/.test(h) ? 10 : 0,
      style: shouting ? 0 : 5
    };
    const tips = [];
    if (chars < opts.min) tips.push(`short: add about ${d} characters`);
    if (chars > opts.max) tips.push(`long: may be cut off after about ${opts.max} characters, trim ${d}`);
    if (words.length < 6) tips.push('use at least 6 words');
    if (words.length > 12) tips.push('use 12 words or fewer');
    if (!found.length) tips.push('add a power word');
    if (!parts.number) tips.push('a number (7 ways, 2026) often helps');
    if (!parts.hook) tips.push('try a How/Why opening or a question');
    if (shouting) tips.push('avoid ALL CAPS words and !! or ??');
    return { headline: h, chars, words: words.length, found, parts, score: L.sum(Object.values(parts)), tips };
  }

  const spec = {
    inputs: [
      { id: 'headlines', label: 'Headlines (one per line)', type: 'textarea', value: '7 Simple Ways to Save Money on Your Electricity Bill\nHow to Pass the CSS Exam on Your First Try\nElectricity bills', wide: true },
      { id: 'min', label: 'Ideal length from (characters)', type: 'number', value: '40' },
      { id: 'max', label: 'Ideal length to (characters)', type: 'number', value: '60', help: 'Search results usually show about 50–60 characters of a title.' },
      { id: 'extra', label: 'Your own power words (comma separated)', type: 'text', value: '', placeholder: 'e.g. Pakistan, budget, rupees' }
    ],
    compute(v) {
      const lines = String(v.headlines === undefined || v.headlines === null ? '' : v.headlines).split(/\r?\n/).map(s => s.trim()).filter(Boolean);
      if (!lines.length) L.fail('Type at least one headline.');
      if (lines.length > MAX_LINES) L.fail('Check at most 200 headlines at a time.');
      lines.forEach((l, i) => { if (l.length > MAX_LEN) L.fail(`Headline ${i + 1} is over 300 characters; that is a paragraph, not a headline.`); });
      const min = num(v.min, 'Ideal length from', { integer: true, min: 10, max: 200 });
      const max = num(v.max, 'Ideal length to', { integer: true, min: 10, max: 200 });
      if (min > max) L.fail('The ideal length "from" must not be more than "to".');
      const extra = String(v.extra || '').split(',').map(s => s.trim().toLowerCase()).filter(Boolean);
      const res = lines.map(h => analyse(h, { min, max, extra }));
      const best = res.reduce((a, b) => (b.score > a.score ? b : a));
      const P = best.parts;
      return {
        items: [
          { label: res.length > 1 ? 'Strongest headline' : 'Headline', value: best.headline },
          { label: 'Score', value: `${best.score} / 100` },
          { label: 'Breakdown', value: `length ${P.length}/30, words ${P.words}/20, power words ${P.power}/25, number ${P.number}/10, hook ${P.hook}/10, style ${P.style}/5` },
          { label: 'Characters / words', value: `${best.chars} / ${best.words}` },
          { label: 'Power words found', value: best.found.join(', ') || 'none' },
          { label: 'Suggestions', value: best.tips.join('; ') || 'none, it ticks every box' }
        ],
        table: { columns: ['Headline', 'Score', 'Characters', 'Words', 'Power words', 'Suggestions'],
          rows: res.map(r => [r.headline, r.score, r.chars, r.words, r.found.join(', ') || '—', r.tips.join('; ') || '—']) },
        note: 'The score is a rule of thumb built from common copywriting advice. It cannot predict clicks; a clear, honest headline beats one stuffed with power words.'
      };
    }
  };
  return { meta, spec, analyse };
});
