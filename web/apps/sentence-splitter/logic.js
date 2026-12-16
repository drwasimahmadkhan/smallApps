(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'sentence-splitter',
    name: 'Sentence Splitter',
    tagline: 'Break text into one sentence per line',
    features: ['Ends sentences at . ! ? … and the Urdu full stop ۔ and question mark ؟',
      'Does not break after titles like Mr., Dr., Prof. or Engr., initials like J. K. or U.S., decimals like 3.5 or web addresses',
      'Add your own abbreviations', 'Words per sentence, with the longest sentence flagged for editing']
  };
  const MAX = 500000;
  // Abbreviations that are (almost) never the end of a sentence.
  const TITLES = ['mr', 'mrs', 'ms', 'dr', 'prof', 'sr', 'jr', 'st', 'mt', 'gen', 'col', 'capt', 'lt', 'sgt', 'maj', 'brig', 'rev', 'hon', 'engr', 'messrs',
    'vs', 'dept', 'govt', 'cf', 'al'];
  // Abbreviations that only continue the sentence when a number follows (No. 5, p. 12, approx. 300).
  const NUMBERED = new Set(['no', 'nos', 'fig', 'figs', 'vol', 'vols', 'pp', 'p', 'approx', 'est', 'ref', 'tel', 'ext', 'art', 'sec', 'ch']);
  const TERM = '.!?…۔؟';
  const CLOSE = '"\'”’)]»';

  function isLower(c) { return !!c && c !== c.toUpperCase() && c === c.toLowerCase(); }

  /** Split one block of text into sentences. */
  function splitBlock(s, abbr) {
    const out = [];
    let start = 0, i = 0;
    while (i < s.length) {
      if (!TERM.includes(s[i])) { i++; continue; }
      let j = i;
      while (j < s.length && TERM.includes(s[j])) j++;
      const onlyDot = j - i === 1 && s[i] === '.';
      while (j < s.length && CLOSE.includes(s[j])) j++;
      let m = j;
      while (m < s.length && /\s/.test(s[m])) m++;
      let brk = j >= s.length || (m > j && !isLower(s[m]));
      if (brk && onlyDot && j < s.length) {
        const tok = (/([\p{L}\p{N}.]+)$/u.exec(s.slice(start, i)) || ['', ''])[1];
        const t = tok.toLowerCase();
        if (NUMBERED.has(t)) brk = !/\p{N}/u.test(s[m]);
        else if (abbr.has(t) || /^\p{Lu}$/u.test(tok) || (tok.includes('.') && /^[\p{L}.]+$/u.test(tok))) brk = false;
      }
      if (brk) {
        const sent = s.slice(start, j).trim();
        if (sent) out.push(sent);
        start = j;
      }
      i = j;
    }
    const rest = s.slice(start).trim();
    if (rest) out.push(rest);
    return out;
  }

  function split(text, o) {
    const opts = o || {};
    const abbr = new Set(TITLES.concat((opts.extra || []).map(a => a.toLowerCase().replace(/\.$/, ''))));
    const t = String(text).replace(/\r\n?/g, '\n');
    const blocks = opts.keepLines ? t.split('\n') : t.split(/\n[ \t]*\n/).map(b => b.replace(/\s*\n\s*/g, ' '));
    return blocks.flatMap(b => splitBlock(b, abbr));
  }

  const wordCount = s => (s.match(/[\p{L}\p{M}\p{N}]+(?:['’.,-][\p{L}\p{M}\p{N}]+)*/gu) || []).length;

  const spec = {
    inputs: [
      { id: 'text', label: 'Text', type: 'textarea', value: 'Dr. Ayesha Khan reached Lahore at 3.30 p.m. on Monday. Was the train late? No! It left Karachi on time.\nیہ کتاب اچھی ہے۔ کیا آپ نے پڑھی؟', wide: true },
      { id: 'keepLines', label: 'Also start a new sentence at every line break', type: 'checkbox', value: false },
      { id: 'extra', label: 'Extra abbreviations that do not end a sentence (comma separated)', type: 'text', value: '', placeholder: 'e.g. Mohd, Pvt, Univ' },
      { id: 'numbered', label: 'Number the sentences', type: 'checkbox', value: false }
    ],
    compute(v) {
      const text = String(v.text === undefined || v.text === null ? '' : v.text);
      if (!text.trim()) L.fail('Type or paste some text to split.');
      if (text.length > MAX) L.fail('The text is too long (over 500,000 characters).');
      const extra = String(v.extra || '').split(',').map(s => s.trim()).filter(Boolean);
      const bad = extra.find(a => !/^[\p{L}.]{1,20}$/u.test(a));
      if (bad) L.fail(`"${bad.slice(0, 30)}" is not an abbreviation: use letters only, like Mohd or Pvt.`);
      const sents = split(text, { keepLines: !!v.keepLines, extra });
      const counts = sents.map(wordCount);
      const total = L.sum(counts);
      const longestI = counts.indexOf(Math.max.apply(null, counts));
      return {
        items: [
          { label: 'Sentences', value: String(sents.length) },
          { label: 'Words', value: L.fmtSmart(total) },
          { label: 'Average words per sentence', value: L.fmt(total / sents.length, 1) },
          { label: 'Longest sentence', value: `#${longestI + 1}, ${counts[longestI]} words` + (counts[longestI] > 25 ? ' (over 25 words: consider splitting)' : '') }
        ],
        text: sents.map((s, i) => (v.numbered ? `${i + 1}. ` : '') + s).join('\n'), filename: 'sentences.txt',
        table: { columns: ['#', 'Words', 'Sentence'], rows: sents.map((s, i) => [i + 1, counts[i], s]) },
        note: 'Splitting is rule based. A sentence that ends with an abbreviation or a lone capital letter (Plan B.) may be joined to the next one; check those by eye.'
      };
    }
  };
  return { meta, spec, split, wordCount };
});
