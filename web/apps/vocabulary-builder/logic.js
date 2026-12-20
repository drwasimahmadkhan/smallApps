(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'vocabulary-builder',
    name: 'Vocabulary Builder',
    tagline: 'Word lists with meanings and practice',
    features: ['Keep your own word list with meanings and example sentences (any language, Urdu too), saved in this browser', 'Practice by typing the word for each meaning, with optional first-letter hints',
      'Or practice by picking the right meaning from four choices', 'Marks each answer as you go, spots near-misses in spelling, and lists the words to revise',
      'Round number reshuffles the questions; the same number always gives the same order']
  };

  const MAX_WORDS = 500;
  const SAMPLE = [
    'diligent - hard-working and careful; محنتی | She is a diligent student.',
    'ambiguous - having more than one possible meaning | The question was ambiguous.',
    'candid - honest and direct; صاف گو',
    'meticulous - paying great attention to detail',
    'resilient - able to recover quickly from difficulties',
    'scarce - not enough of something; کمیاب | Water is scarce in summer.',
    'eloquent - speaking well and convincingly',
    'frugal - careful not to waste money; کفایت شعار',
    'tedious - long and boring',
    'vivid - very bright and clear | a vivid memory'
  ].join('\n');

  /** "word - meaning | example" (also "word: meaning" or "word = meaning"). */
  function parseList(text) {
    const words = [];
    const seen = new Map();
    L.lines(text).forEach((raw, i) => {
      const line = raw.trim();
      if (!line || line.startsWith('#')) return;
      const m = /^(.+?)\s+[-–—=]\s+(.+)$/.exec(line) || /^([^:=]+?)\s*[:=]\s*(.+)$/.exec(line);
      if (!m) L.fail(`Line ${i + 1} ("${line.slice(0, 40)}"): write it as word - meaning.`);
      const word = m[1].trim();
      const [meaning, example] = m[2].split('|').map(s => s.trim());
      if (!word || !meaning) L.fail(`Line ${i + 1}: both the word and its meaning are needed.`);
      if (word.length > 60 || meaning.length > 300) L.fail(`Line ${i + 1}: the word (60 characters) or meaning (300) is too long.`);
      const key = norm(word);
      if (seen.has(key)) L.fail(`"${word}" is in the list twice (lines ${seen.get(key)} and ${i + 1}).`);
      seen.set(key, i + 1);
      words.push({ word, meaning, example: example || '' });
    });
    if (words.length > MAX_WORDS) L.fail(`At most ${MAX_WORDS} words in one list.`);
    return words;
  }

  function norm(s) { return String(s).normalize('NFC').toLowerCase().replace(/\s+/g, ' ').trim(); }

  /** Edit distance, for spotting a one-letter slip. */
  function distance(a, b) {
    const d = Array.from({ length: a.length + 1 }, (_, i) => [i]);
    for (let j = 1; j <= b.length; j++) d[0][j] = j;
    for (let i = 1; i <= a.length; i++) for (let j = 1; j <= b.length; j++) {
      d[i][j] = Math.min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
      if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) d[i][j] = Math.min(d[i][j], d[i - 2][j - 2] + 1);
    }
    return d[a.length][b.length];
  }

  /** The questions for a round: the first n words of a seeded shuffle; for choose mode, options too. */
  function round(words, n, seed, choose) {
    const rand = L.rng(seed);
    const order = L.shuffle(words.map((w, i) => i), rand).slice(0, n);
    return order.map(i => {
      if (!choose) return { i };
      const others = L.shuffle(words.map((w, k) => k).filter(k => k !== i && norm(words[k].meaning) !== norm(words[i].meaning)), rand).slice(0, 3);
      const opts = L.shuffle([i].concat(others), rand);
      return { i, opts, answer: opts.indexOf(i) };
    });
  }

  const LET = 'abcd';
  const spec = {
    inputs: [
      { id: 'mode', label: 'Mode', type: 'select', value: 'type', options: [{ value: 'type', label: 'Practice: type the word for each meaning' },
        { value: 'choose', label: 'Practice: pick the meaning of each word' }, { value: 'list', label: 'Show my word list' }] },
      { id: 'answers', label: 'Your answers (one per line, in order)', type: 'textarea', rows: 5, value: '', wide: true, placeholder: 'Type mode: the words.\nPick mode: a, b, c or d.' },
      { id: 'count', label: 'Questions per round', type: 'number', value: '10' },
      { id: 'seed', label: 'Round number', type: 'number', value: '1', help: 'Change it for a new order.' },
      { id: 'hints', label: 'Show hints (first letter and length)', type: 'checkbox', value: true },
      { id: 'words', label: 'My word list (word - meaning | example)', type: 'textarea', rows: 4, wide: true, value: SAMPLE,
        help: 'Kept at the bottom so it is out of sight while you practise. One word per line; the example after | is optional.' }
    ],
    compute(v) {
      const mode = v.mode === undefined || v.mode === '' ? 'type' : v.mode;
      L.choice({ type: 1, choose: 1, list: 1 }, mode, 'mode');
      const words = parseList(v.words);
      if (!words.length) L.fail('Add some words to your list, one per line, like: diligent - hard-working.');
      if (mode === 'list') {
        const sorted = words.slice().sort((a, b) => a.word.localeCompare(b.word));
        return {
          items: [{ label: 'Words in your list', value: String(words.length) }, { label: 'With example sentences', value: String(words.filter(w => w.example).length) },
            { label: 'Longest word', value: words.reduce((m, w) => (w.word.length > m.length ? w.word : m), '') }],
          table: { caption: 'Word list (A to Z)', columns: ['Word', 'Meaning', 'Example'], rows: sorted.map(w => [w.word, w.meaning, w.example]) }
        };
      }
      const count = L.num(v.count, 'Questions per round', { integer: true, min: 1, max: 100 });
      const seed = L.num(v.seed, 'Round number', { integer: true, min: 1, max: 999999 });
      if (mode === 'choose' && words.length < 2) L.fail('Picking a meaning needs at least 2 words in the list.');
      const n = Math.min(count, words.length);
      const qs = round(words, n, seed, mode === 'choose');
      const lines = String(v.answers === undefined || v.answers === null ? '' : v.answers).split(/\r?\n/);
      while (lines.length && lines[lines.length - 1].trim() === '') lines.pop();
      if (lines.length > n) L.fail(`You typed ${lines.length} answer lines but this round has ${n} questions.`);
      const results = qs.map((q, k) => {
        const w = words[q.i];
        const given = (lines[k] || '').trim();
        if (!given) return { q, w, given: '', state: '' };
        if (mode === 'choose') {
          const c = given.toLowerCase().replace(/[).]$/, '');
          const pick = LET.indexOf(c);
          if (c.length !== 1 || pick < 0 || pick >= q.opts.length) L.fail(`Answer ${k + 1} ("${given}") should be a letter from a to ${LET[q.opts.length - 1]}.`);
          return { q, w, given: `${c}) ${words[q.opts[pick]].meaning}`, state: pick === q.answer ? 'right' : 'wrong' };
        }
        const ok = norm(given) === norm(w.word);
        const near = !ok && w.word.length >= 4 && distance(norm(given), norm(w.word)) === 1;
        return { q, w, given, state: ok ? 'right' : near ? 'near' : 'wrong' };
      });
      const done = results.filter(r => r.state);
      const right = done.filter(r => r.state === 'right').length;
      const prompt = (r, k) => {
        if (mode === 'choose') return `${k + 1}. ${r.w.word}\n` + r.q.opts.map((i, j) => `   ${LET[j]}) ${words[i].meaning}`).join('\n');
        const hint = v.hints ? `  (${r.w.word[0]}…, ${[...r.w.word].length} letters${/\s/.test(r.w.word) ? ', more than one word' : ''})` : '';
        return `${k + 1}. ${r.w.meaning}${hint}`;
      };
      const mark = r => (r.state === 'right' ? '✓' : r.state === 'near' ? '✗ (one letter off)' : r.state === 'wrong' ? '✗' : '');
      const revise = done.filter(r => r.state !== 'right').map(r => r.w.word);
      return {
        items: [
          { label: 'Score so far', value: done.length ? `${right} / ${done.length} (${L.fmtSmart(L.round(right / done.length * 100, 1))}%)` : 'Answer the first question below', highlight: true },
          { label: 'Answered', value: `${done.length} of ${n}` },
          { label: 'Words to revise', value: revise.length ? revise.join(', ') : done.length ? 'None yet' : '—' }
        ],
        text: (mode === 'choose' ? 'Pick the meaning (type a, b, c or d on each line)\n\n' : 'Type the word for each meaning\n\n') + results.map(prompt).join(mode === 'choose' ? '\n\n' : '\n'),
        table: { caption: 'Checked answers', columns: ['#', mode === 'choose' ? 'Word' : 'Meaning', 'Your answer', 'Result', 'Right answer'],
          rows: done.length ? results.map((r, k) => ({ r, k })).filter(({ r }) => r.state).map(({ r, k }) => [k + 1, mode === 'choose' ? r.w.word : r.w.meaning, r.given, mark(r),
            r.state === 'right' ? '' : (mode === 'choose' ? `${LET[r.q.answer]}) ${r.w.meaning}` : r.w.word) + (r.w.example ? ` — ${r.w.example}` : '')]) : [['', 'No answers yet', '', '', '']] },
        note: n < count ? `Your list has ${words.length} words, so this round has ${n} questions.` : ''
      };
    }
  };
  return { meta, spec, parseList, round, distance };
});
