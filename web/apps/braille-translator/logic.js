(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'braille-translator',
    name: 'Braille Translator',
    tagline: 'Text to Grade 1 Braille characters',
    features: ['English text to uncontracted (Grade 1) Unified English Braille, as Unicode braille cells you can copy or print',
      'Capital letter, capitalised word and capitals passage indicators', 'Numbers with the numeric indicator, decimals and the grade 1 indicator after numbers',
      'Common punctuation and signs; a table of the dot numbers of every cell used']
  };
  const MAX = 20000;

  /** A braille cell from its dot numbers, e.g. '145' = dots 1, 4 and 5. */
  function cell(dots) { return String.fromCharCode(0x2800 + Array.from(dots).reduce((a, d) => a | (1 << (Number(d) - 1)), 0)); }

  const LETTER_DOTS = ['1', '12', '14', '145', '15', '124', '1245', '125', '24', '245', '13', '123', '134', '1345', '135', '1234', '12345', '1235', '234', '2345',
    '136', '1236', '2456', '1346', '13456', '1356'];
  const letterDots = c => LETTER_DOTS[c.toLowerCase().charCodeAt(0) - 97];
  const digitDots = d => LETTER_DOTS[d === '0' ? 9 : Number(d) - 1]; // 1-9 = a-i, 0 = j
  const IND = { cap: ['6'], capWord: ['6', '6'], capPassage: ['6', '6', '6'], capEnd: ['6', '3'], num: ['3456'], g1: ['56'] };
  // Unified English Braille signs.
  const PUNCT = {
    ',': ['2'], ';': ['23'], ':': ['25'], '.': ['256'], '!': ['235'], '?': ['236'], "'": ['3'], '-': ['36'],
    '(': ['5', '126'], ')': ['5', '345'], '[': ['46', '126'], ']': ['46', '345'], '{': ['456', '126'], '}': ['456', '345'],
    '/': ['456', '34'], '\\': ['456', '16'], '&': ['4', '12346'], '@': ['4', '1'], '#': ['456', '1456'], '%': ['46', '356'],
    '$': ['4', '234'], '£': ['4', '123'], '€': ['4', '15'], '*': ['5', '35'], '+': ['5', '235'], '=': ['5', '2356'], '<': ['4', '126'], '>': ['4', '345'],
    '×': ['5', '236'], '÷': ['5', '34'], '~': ['4', '35'], '_': ['46', '36'], '–': ['6', '36'], '—': ['5', '6', '36'], '…': ['256', '256', '256'],
    '“': ['236'], '”': ['356'], '‘': ['6', '236']
  };
  const NAMES = { '6': 'capital', '6 6': 'capitalised word', '6 6 6': 'capitals passage', '6 3': 'capitals end', '3456': 'number follows', '56': 'grade 1 (letter, not a digit)' };

  const isLetter = c => /^[A-Za-z]$/.test(c);
  const isUpper = c => /^[A-Z]$/.test(c);
  const isDigit = c => /^[0-9]$/.test(c);
  const isApos = c => c === "'" || c === '’';

  /** Capital indicators to put before (and capitals-end after) letters of one word, outside a capitals passage. */
  function capMarks(w) {
    const before = {}, after = {};
    let i = 0;
    while (i < w.length) {
      if (!isLetter(w[i])) { i++; continue; }
      // a letters-sequence: letters, with apostrophes between letters (CAN'T)
      let j = i;
      while (j < w.length && (isLetter(w[j]) || (isApos(w[j]) && isLetter(w[j - 1] || '') && isLetter(w[j + 1] || '')))) j++;
      const letters = [];
      for (let k = i; k < j; k++) if (isLetter(w[k])) letters.push(k);
      if (letters.every(k => isUpper(w[k]))) before[i] = letters.length > 1 ? IND.capWord : IND.cap;
      else {
        let a = 0;
        while (a < letters.length) {
          if (!isUpper(w[letters[a]])) { a++; continue; }
          let b = a; while (b < letters.length && isUpper(w[letters[b]])) b++;
          if (b - a === 1) before[letters[a]] = IND.cap;
          else { before[letters[a]] = IND.capWord; if (b < letters.length) after[letters[b - 1]] = IND.capEnd; }
          a = b;
        }
      }
      i = j;
    }
    return { before, after };
  }

  const fullyCaps = w => /[A-Za-z]/.test(w) && !/[a-z]/.test(w);

  /** Translate one line; returns an array of cells-or-text pieces and records indicators and unknown characters. */
  function line(text, stats) {
    const parts = text.split(/([ \t]+)/);
    const words = parts.map((p, i) => ({ p, i, word: p !== '' && !/^[ \t]+$/.test(p) })).filter(x => x.word);
    // capitals passage: three or more fully capitalised words in a row
    const passage = new Map();
    for (let a = 0; a < words.length;) {
      if (!fullyCaps(words[a].p)) { a++; continue; }
      let b = a; while (b < words.length && fullyCaps(words[b].p)) b++;
      if (b - a >= 3) { passage.set(words[a].i, 'start'); for (let k = a + 1; k < b - 1; k++) passage.set(words[k].i, 'mid'); passage.set(words[b - 1].i, 'end'); }
      a = b;
    }
    let out = '';
    const put = dots => { out += dots.map(cell).join(''); const k = dots.join(' '); if (NAMES[k]) stats.indicators.add(NAMES[k]); };
    parts.forEach((w, idx) => {
      if (w === '') return;
      if (/^[ \t]+$/.test(w)) { out += w.replace(/\t/g, ' '); return; }
      const pas = passage.get(idx);
      const marks = pas ? { before: {}, after: {} } : capMarks(w);
      if (pas === 'start') put(IND.capPassage);
      const lastLetter = (() => { for (let k = w.length - 1; k >= 0; k--) if (isLetter(w[k])) return k; return -1; })();
      const chars = Array.from(w);
      let numeric = false;
      // index into w by code units; chars outside the BMP are rare here and simply copied
      for (let i = 0, ci = 0; ci < chars.length; ci++) {
        const c = chars[ci], next = chars[ci + 1] || '', prev = chars[ci - 1] || '';
        if (isLetter(c)) {
          const pre = marks.before[i];
          if (numeric && !pre && 'abcdefghij'.includes(c.toLowerCase())) put(IND.g1);
          numeric = false;
          if (pre) put(pre);
          put([letterDots(c)]);
          if (marks.after[i]) put(marks.after[i]);
          if (pas === 'end' && i === lastLetter) put(IND.capEnd);
        } else if (isDigit(c)) {
          if (!numeric) { put(IND.num); numeric = true; }
          put([digitDots(c)]);
        } else if (numeric && (c === '.' || c === ',') && isDigit(next)) {
          put([c === '.' ? '256' : '2']); // decimal point or digit-group comma: stays a number
        } else {
          numeric = false;
          let dots = PUNCT[c];
          if (c === '"') dots = !prev || /[\s([{]/.test(prev) ? ['236'] : ['356'];
          if (c === '‘') stats.openSingle++;
          if (c === '’') {
            // closing single quote only when one was opened; otherwise an apostrophe (don’t, students’)
            if (stats.openSingle > 0 && !(isLetter(prev) && isLetter(next))) { dots = ['6', '356']; stats.openSingle--; } else dots = ['3'];
          }
          if (dots) put(dots);
          else { out += c; stats.unknown.add(c); }
        }
        i += c.length;
      }
    });
    return out;
  }

  function translate(text) {
    const stats = { indicators: new Set(), unknown: new Set(), openSingle: 0 };
    const out = String(text).split(/\r?\n/).map(l => line(l, stats)).join('\n');
    return { braille: out, indicators: [...stats.indicators], unknown: [...stats.unknown] };
  }

  const dotsOf = ch => { const n = ch.charCodeAt(0) - 0x2800; return [1, 2, 3, 4, 5, 6].filter(d => n & (1 << (d - 1))).join('') || '(blank)'; };

  const spec = {
    inputs: [
      { id: 'text', label: 'Text (English letters, numbers and punctuation)', type: 'textarea', value: 'Hello, Ali! Room 3B costs $25.50.\nWelcome to PIA flight PK 301.', wide: true },
      { id: 'space', label: 'Spaces between words', type: 'select', value: 'blank', options: [{ value: 'blank', label: 'Blank braille cell ⠀ (U+2800)' }, { value: 'plain', label: 'Ordinary space' }] },
      { id: 'table', label: 'List the dots of every cell used', type: 'checkbox', value: true }
    ],
    compute(v) {
      const text = String(v.text === undefined || v.text === null ? '' : v.text);
      if (!text.trim()) L.fail('Type some text to turn into braille.');
      if (text.length > MAX) L.fail('Keep the text under 20,000 characters.');
      if (v.space !== 'blank' && v.space !== 'plain') L.fail('Choose how to show spaces.');
      const r = translate(text);
      if (r.unknown.length && !/[⠀-⣿]/.test(r.braille)) L.fail('None of these characters can be written in Grade 1 English braille here. Use English letters, digits and common punctuation.');
      const braille = v.space === 'blank' ? r.braille.replace(/ /g, '⠀') : r.braille;
      const cells = Array.from(r.braille).filter(c => c >= '⠀' && c <= '⣿');
      const used = [...new Set(cells)];
      return {
        items: [
          { label: 'Braille', value: braille.length > 400 ? braille.slice(0, 400) + '…' : braille },
          { label: 'Braille cells', value: L.fmtSmart(cells.length) },
          { label: 'Indicators used', value: r.indicators.join(', ') || 'none' },
          { label: 'Not translated (left as they are)', value: r.unknown.length ? r.unknown.join(' ') : 'none' }
        ],
        text: braille, filename: 'braille.txt',
        table: v.table ? { caption: 'Cells used', columns: ['Cell', 'Dots'], rows: used.map(c => [c, dotsOf(c)]) } : undefined,
        note: 'Grade 1 (uncontracted) Unified English Braille, shown as Unicode braille patterns. It does not use Grade 2 contractions, and letters with accents, Urdu and emoji are left as they are. For documents a braille reader will rely on, have a certified transcriber check it.'
      };
    }
  };
  return { meta, spec, translate, cell };
});
