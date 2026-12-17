(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'spelling-practice',
    name: 'Spelling Practice',
    tagline: 'Hear a word and type it',
    features: ['The browser reads each word aloud, with a sentence that uses it, like a spelling test at school', 'Four built-in lists (early classes, middle classes, commonly misspelled words, science words) that stay hidden while you practise',
      'Or a parent or teacher types their own list', 'Tick "Say it again" to hear the word once more; optional written clue sentence for when sound is off',
      'Each answer is marked as you go; the right spellings and your score show at the end', 'Test number shuffles the words; the same number gives the same test']
  };

  // word: a sentence that uses it (the clue shows it with a blank).
  const LISTS = {
    early: ['Early classes (1-3)', [
      ['because', 'I stayed home because it was raining.'], ['friend', 'Ali is my best friend.'], ['school', 'We walk to school every morning.'], ['water', 'Please drink a glass of water.'],
      ['people', 'Many people came to the wedding.'], ['little', 'The little kitten was asleep.'], ['house', 'Our house has a green door.'], ['again', 'Please say that again.'],
      ['every', 'I brush my teeth every night.'], ['could', 'She could swim when she was five.'], ['said', 'The teacher said well done.'], ['where', 'Where is my pencil?']]],
    middle: ['Middle classes (4-6)', [
      ['beautiful', 'The garden looks beautiful in spring.'], ['different', 'Every fingerprint is different.'], ['important', 'Sleep is important for health.'], ['separate', 'Keep the eggs separate from the flour.'],
      ['believe', 'I believe you can win.'], ['February', 'February is the shortest month.'], ['Wednesday', 'We have sports on Wednesday.'], ['library', 'I borrowed a book from the library.'],
      ['through', 'The train went through a tunnel.'], ['thought', 'I thought it would rain.'], ['enough', 'Is there enough food for everyone?'], ['answer', 'Write your answer in the box.']]],
    tricky: ['Commonly misspelled words', [
      ['necessary', 'An umbrella is necessary today.'], ['accommodate', 'The hall can accommodate two hundred guests.'], ['definitely', 'I will definitely come.'], ['government', 'The government built a new road.'],
      ['environment', 'Plastic harms the environment.'], ['occasion', 'Eid is a happy occasion.'], ['receive', 'Did you receive my letter?'], ['embarrass', 'Please do not embarrass me.'],
      ['rhythm', 'Clap to the rhythm of the song.'], ['tomorrow', 'The exam is tomorrow.'], ['address', 'Write your address on the form.'], ['achieve', 'Work hard to achieve your goals.']]],
    science: ['Science words', [
      ['photosynthesis', 'Plants make food by photosynthesis.'], ['oxygen', 'We breathe in oxygen.'], ['temperature', 'Water boils at a temperature of 100 degrees.'], ['vertebrate', 'A fish is a vertebrate because it has a backbone.'],
      ['magnet', 'A magnet pulls iron nails.'], ['energy', 'Food gives us energy.'], ['gravity', 'Gravity pulls the ball down.'], ['organism', 'A tree is a living organism.'],
      ['nutrient', 'Protein is an important nutrient.'], ['evaporation', 'Puddles dry up by evaporation.'], ['molecule', 'A water molecule has three atoms.'], ['skeleton', 'The skeleton protects our organs.']]]
  };

  /** Clue: the sentence with the word blanked out. */
  function clue(word, sentence) {
    if (!sentence) return '';
    const re = new RegExp('(?<!\\p{L})' + word.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '(?!\\p{L})', 'giu');
    return sentence.replace(re, '_'.repeat(Math.max(4, Math.min(12, word.length))));
  }

  function customList(text) {
    const words = [];
    L.lines(text).forEach((raw, i) => {
      const line = raw.trim();
      if (!line) return;
      const [w, s] = line.split('|').map(x => x.trim());
      if (!/^[\p{L}][\p{L}'’-]*(?: [\p{L}][\p{L}'’-]*)*$/u.test(w)) L.fail(`Line ${i + 1} ("${w.slice(0, 30)}"): write one word (letters only), then | and a sentence if you like.`);
      if (w.length > 40) L.fail(`Line ${i + 1}: the word is too long.`);
      words.push([w, s || '']);
    });
    if (!words.length) L.fail('Type your own words, one per line (optionally: word | a sentence that uses it).');
    if (words.length > 200) L.fail('At most 200 words in your own list.');
    if (new Set(words.map(w => w[0].toLowerCase())).size !== words.length) L.fail('A word is in your list twice.');
    return words;
  }

  function makeTest(words, n, seed) { return L.shuffle(words, L.rng(seed)).slice(0, n); }

  // Speaking happens in the browser only, once per word (or when "Say it again" is toggled).
  let spokenKey = null;
  // Browsers only allow speech after the person has clicked or typed on the page.
  function activated() { return typeof navigator === 'undefined' || !navigator.userActivation || navigator.userActivation.hasBeenActive; }
  function canSpeak() { return typeof window !== 'undefined' && !!window.speechSynthesis && typeof window.SpeechSynthesisUtterance === 'function'; }
  function say(text) {
    try {
      window.speechSynthesis.cancel();
      const u = new window.SpeechSynthesisUtterance(text);
      u.lang = 'en-GB'; u.rate = 0.85;
      window.speechSynthesis.speak(u);
    } catch (e) { /* sound not available */ }
  }

  const spec = {
    inputs: [
      { id: 'list', label: 'Word list', type: 'select', value: 'early', options: Object.keys(LISTS).map(k => ({ value: k, label: LISTS[k][0] })).concat([{ value: 'custom', label: 'My own words (type them below)' }]) },
      { id: 'count', label: 'Words in the test', type: 'number', value: '10' },
      { id: 'seed', label: 'Test number', type: 'number', value: '1', help: 'Change it for a new order.' },
      { id: 'speak', label: 'Read each word aloud', type: 'checkbox', value: true },
      { id: 'again', label: 'Say it again (tick or untick to repeat the word)', type: 'checkbox', value: false },
      { id: 'clues', label: 'Show a written clue sentence', type: 'checkbox', value: false },
      { id: 'answers', label: 'Your spellings (one per line, in order)', type: 'textarea', rows: 6, value: '', wide: true, placeholder: 'Listen, type the word, press Enter for the next one.' },
      { id: 'custom', label: 'My own words (word | sentence), only for "My own words"', type: 'textarea', rows: 3, value: '', wide: true, placeholder: 'mosque | We pray at the mosque.' }
    ],
    compute(v) {
      const key = v.list === undefined || v.list === '' ? 'early' : v.list;
      const words = key === 'custom' ? customList(v.custom) : L.choice(LISTS, key, 'word list')[1];
      const count = L.num(v.count, 'Words in the test', { integer: true, min: 1, max: 100 });
      const seed = L.num(v.seed, 'Test number', { integer: true, min: 1, max: 999999 });
      const n = Math.min(count, words.length);
      const test = makeTest(words, n, seed);
      const lines = String(v.answers === undefined || v.answers === null ? '' : v.answers).split(/\r?\n/);
      while (lines.length && lines[lines.length - 1].trim() === '') lines.pop();
      if (lines.length > n) L.fail(`There are ${lines.length} answer lines but the test has ${n} words: remove the extra lines.`);
      const given = test.map((w, i) => (lines[i] || '').trim());
      given.forEach((g, i) => { if (g.length > 60) L.fail(`Line ${i + 1} is too long for one word.`); });
      const right = test.map((w, i) => given[i] !== '' && given[i].normalize('NFC').toLowerCase() === w[0].normalize('NFC').toLowerCase());
      const curIdx = given.findIndex(g => g === '');
      const done = curIdx < 0;
      const answered = given.filter(Boolean).length;
      const score = right.filter(Boolean).length;
      const speech = canSpeak();
      const waiting = speech && v.speak && !activated();
      if (!done && v.speak && speech && !waiting) {
        const k = [key, seed, n, curIdx, !!v.again, key === 'custom' ? v.custom : ''].join('|');
        if (k !== spokenKey) {
          spokenKey = k;
          const [w, s] = test[curIdx];
          say(s ? `${w}. ${s} ${w}.` : `${w}. ${w}.`);
        }
      }
      if (done) spokenKey = null;
      const cur = done ? null : test[curIdx];
      const items = [
        done ? { label: 'Test finished', value: `${score} / ${n} spelled correctly (${L.fmtSmart(L.round(score / n * 100, 1))}%)`, highlight: true }
          : { label: `Word ${curIdx + 1} of ${n}`, value: `Listen, then type it on line ${curIdx + 1}`, highlight: true },
        { label: 'Correct so far', value: `${score} of ${answered}` },
        { label: 'Sound', value: !v.speak ? 'Off (use the clues, or have someone read the words)' : waiting ? 'Tick "Say it again" to hear the first word (browsers only speak after you click)' : speech ? 'On: tick or untick "Say it again" to hear the word again' : 'This browser cannot read aloud here; turn on the clues or have someone read the words' }
      ];
      if (cur && v.clues) items.push({ label: 'Clue', value: (cur[1] ? clue(cur[0], cur[1]) + '  ' : '') + `(${[...cur[0]].length} letters, starts with "${cur[0][0].toLowerCase()}")` });
      const marks = test.map((w, i) => (given[i] === '' ? `${String(i + 1).padStart(2)}. ` : `${String(i + 1).padStart(2)}. ${given[i]}  ${right[i] ? '✓' : '✗'}`));
      const result = { items, text: marks.join('\n') };
      if (done) {
        result.table = { caption: score === n ? 'All correct!' : 'Learn these spellings', columns: ['#', 'You wrote', 'Correct spelling', 'Result'],
          rows: test.map((w, i) => [i + 1, given[i], w[0], right[i] ? '✓' : '✗']) };
        result.note = 'Change the test number for a new order, or clear your spellings to try the same test again.';
      } else if (key === 'custom') result.note = 'Your own list is visible on this page, so it suits a parent or teacher reading along.';
      return result;
    }
  };
  return { meta, spec, LISTS, makeTest, clue, customList };
});
