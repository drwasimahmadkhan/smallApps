(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'typing-tutor', name: 'Typing Tutor', tagline: 'Lessons for home row and beyond',
    features: ['Lessons in order: F and J, the home row, home row plus E, I, G and H, the top row, the bottom row, numbers, common words and full sentences',
      'Each lesson uses only the keys learned so far, so you never reach for a key you have not practised',
      'Type in the box: accuracy, errors and words per minute (gross and net) as you go, timed from your first key',
      'Mistakes are marked under the text, with the keys you miss most',
      'Practise on your own text too (paste a paragraph from work or school)']
  };

  const LESSONS = {
    fj: { label: '1. F and J (index fingers)', keys: 'fj', text: 'fff jjj fff jjj fj fj jf jf ffj jjf fjf jfj fjjf jffj ff jj fj jf' },
    home: { label: '2. Home row: a s d f j k l ;', keys: 'asdfjkl;', text: 'asdf jkl; asdf jkl; a sad lad; ask dad; a flask; all fall; add salad; lads ask; dad asks; a lass falls;' },
    homeplus: { label: '3. Home row + e i g h', keys: 'asdfghjkl;ei', text: 'he said; she hid; a fish dish; kids feel glad; his desk is jade; like a hike; a jade lake; idle legs; she sells sea shells' },
    top: { label: '4. Top row: q w e r t y u i o p', keys: 'qwertyuiopasdfghjkl;', text: 'we were there; the quiet street; pour hot water; your old typewriter; write it out; she likes fresh fruit; it is a good deal; try it today' },
    bottom: { label: '5. Bottom row: z x c v b n m , .', keys: 'qwertyuiopasdfghjkl;zxcvbnm,.', text: 'a brave baby can climb. move the box next to the cabin, then come back. zebras run in a mixed zone. vans move on the main road.' },
    numbers: { label: '6. Numbers', keys: '1234567890', text: '1 2 3 4 5 6 7 8 9 0 10 20 30 40 50 12 34 56 78 90 365 24 7 100 1947 2026 14 08 1947' },
    words: { label: '7. 100 common words', keys: null, text: 'the of and to in is you that it he was for on are as with his they at be this have from or one had by word but not what all were we when your can said there use an each which she do how their if will up other about out many then them these so some her would make like him into time has look two more write go see number no way could people my than first water been call who' },
    sentences: { label: '8. Sentences with every letter', keys: null, text: 'The quick brown fox jumps over the lazy dog. Sphinx of black quartz, judge my vow. How vexingly quick daft zebras jump!' },
    pakistan: { label: '9. Sentences: Pakistan', keys: null, text: 'Lahore, Karachi and Islamabad are big cities. Pakistan became independent on 14 August 1947. The Indus is the longest river in Pakistan.' },
    custom: { label: '10. My own text (below)', keys: null, text: null }
  };
  const MAX = 5000;
  const tidy = s => String(s || '').replace(/\r\n?/g, '\n').replace(/[ \t]*\n[ \t]*/g, ' ').replace(/[ \t]+/g, ' ');

  /** Compare what was typed with the target, key by key. */
  function score(target, typed, seconds) {
    const n = typed.length;
    let correct = 0;
    const missed = new Map();
    const marks = [];
    for (let i = 0; i < n; i++) {
      const ok = i < target.length && typed[i] === target[i];
      if (ok) correct++;
      else if (i < target.length) missed.set(target[i], (missed.get(target[i]) || 0) + 1);
      marks.push(ok ? ' ' : '^');
    }
    const errors = n - correct;
    const minutes = seconds / 60;
    const timed = seconds !== null && seconds >= 2 && n > 0;
    const gross = timed ? (n / 5) / minutes : null;
    const net = timed ? Math.max(0, gross - errors / minutes) : null;
    return { n, correct, errors, accuracy: n ? correct / n : null, gross, net, missed, marks, done: n >= target.length };
  }

  /** Target lines of up to 60 characters, each followed by a line of ^ under the mistakes. */
  function marked(target, marks) {
    const out = [];
    for (let i = 0; i < target.length; i += 60) {
      out.push(target.slice(i, i + 60));
      const m = marks.slice(i, i + 60).join('');
      if (m.length) out.push(m.replace(/\s+$/, '') || '');
    }
    if (marks.length > target.length) out.push(`(${marks.length - target.length} extra character${marks.length - target.length === 1 ? '' : 's'} typed past the end)`);
    return out.join('\n');
  }

  const keyName = c => c === ' ' ? 'space' : c;

  // Live timing: starts when the first character is typed into an empty box.
  const clock = { now: () => Date.now() };
  let session = null; // { target, start, end }

  const spec = {
    inputs: [
      { id: 'lesson', label: 'Lesson', type: 'select', value: 'home', options: Object.keys(LESSONS).map(k => ({ value: k, label: LESSONS[k].label })) },
      { id: 'custom', label: 'My own text (for lesson 10)', type: 'textarea', rows: 3, value: 'Practice makes perfect. Keep your eyes on the screen, not on your hands.', wide: true },
      { id: 'typed', label: 'Type here (clear the box to start again)', type: 'textarea', rows: 4, value: '', wide: true, noSave: true, spellcheck: false },
      { id: 'seconds', label: 'Time taken in seconds (blank = timed for you)', type: 'number', value: '' }
    ],
    compute(v) {
      const lesson = L.choice(LESSONS, String(v.lesson), 'lesson');
      const target = lesson.text !== null ? lesson.text : tidy(v.custom).trim();
      if (!target) L.fail('Type or paste your own practice text in the box for lesson 10.');
      if (target.length > MAX) L.fail(`Keep your own text under ${MAX} characters.`);
      const typed = tidy(v.typed).replace(/^ +/, '');
      if (typed.length > MAX + 100) L.fail('That is much more than the lesson text. Clear the box to start again.');
      const secText = String(v.seconds === undefined || v.seconds === null ? '' : v.seconds).trim();
      let seconds = null, timing;
      if (secText) {
        seconds = L.num(secText, 'the time taken', { min: 1, max: 36000 });
        timing = 'as entered';
      } else {
        const now = clock.now();
        if (!typed.length || !session || session.target !== target) session = typed.length === 1 ? { target, start: now, end: null } : typed.length ? { target, start: null } : null;
        if (session && session.start !== null) {
          if (typed.length >= target.length && session.end === null) session.end = now;
          if (typed.length < target.length) session.end = null;
          seconds = ((session.end !== null ? session.end : now) - session.start) / 1000;
          timing = 'timed from your first key';
        } else timing = typed.length ? 'not timed (text was pasted or restored): clear the box and type to time yourself' : 'starts with your first key';
      }
      const s = score(target, typed, seconds);
      const top = [...s.missed].sort((a, b) => b[1] - a[1] || (a[0] < b[0] ? -1 : 1)).slice(0, 5);
      const wpm = s.net === null ? '—' : `${Math.round(s.net)} net (${Math.round(s.gross)} gross)`;
      const items = [
        { label: s.done ? 'Lesson finished' : 'Progress', value: `${Math.min(s.n, target.length)} of ${target.length} characters${s.done ? '' : `; next: "${target.slice(s.n, s.n + 12)}"`}`, highlight: true },
        { label: 'Words per minute', value: wpm },
        { label: 'Accuracy', value: s.accuracy === null ? '—' : `${L.fmt(s.accuracy * 100, 1)}% (${s.errors} error${s.errors === 1 ? '' : 's'})` },
        { label: 'Time', value: seconds === null ? timing : `${L.fmt(seconds, 1)} s, ${timing}` },
        { label: 'Keys you missed most', value: top.length ? top.map(([c, k]) => `${keyName(c)} ×${k}`).join(', ') : 'none' }
      ];
      const tips = lesson.keys ? `Keys in this lesson: ${lesson.keys.split('').join(' ')}. ` : '';
      return {
        items,
        bars: [{ label: 'Progress', value: Math.min(s.n, target.length), max: target.length, display: `${Math.floor(Math.min(s.n, target.length) / target.length * 100)}%` }],
        text: marked(target, s.marks),
        table: top.length ? { caption: 'Mistakes by key', columns: ['Key you should have pressed', 'Times missed'], rows: top.map(([c, k]) => [keyName(c), k]) } : undefined,
        note: `${tips}Rest your fingers on A S D F and J K L ; (the bumps on F and J help). Aim for accuracy first; speed follows. Net speed takes 1 word a minute off for each uncorrected error a minute. ^ marks a mistake.`
      };
    }
  };
  return { meta, spec, LESSONS, score, marked, clock, reset: () => { session = null; } };
});
