(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'typing-speed-test',
    name: 'Typing Speed Test',
    tagline: 'Measure words per minute and accuracy',
    features: ['The clock starts at your first key press and stops when you reach the end of the passage',
      'Speed in words per minute the usual way: characters of correctly typed words (with their spaces) ÷ 5 ÷ minutes',
      'Raw speed (everything typed), accuracy letter by letter, and the words you got wrong side by side',
      'Passages in plain English, with numbers and punctuation, and in Roman Urdu; or paste your own',
      'Already timed yourself? Type the seconds and it scores without the live clock']
  };
  const PASSAGES = {
    easy: 'The sun was up early and the birds sang in the old tree by the gate. We had tea and bread, then walked to the shop to buy milk, eggs and a bag of rice. It was a calm and happy start to the day.',
    standard: 'Lahore wakes up slowly on winter mornings. Fog hangs over the canal, and the first rickshaws cough into life while tea stalls light their stoves. By nine the roads are full, students hurry to college, and the smell of fresh parathas drifts from every corner.',
    numbers: 'Order #4521: 3 kg flour (Rs. 450), 2 dozen eggs (Rs. 760) and 1.5 litres of oil (Rs. 1,250). Total: Rs. 2,460. Delivery on 17-12-2026 between 10:30 and 12:00; call 0300-1234567 if late!',
    roman: 'Aaj subah mausam bohat acha tha. Hum ne chai pi aur phir bazaar gaye. Wahan sabzi, phal aur doodh khareeda. Wapsi par ammi ke liye gajar ka halwa bhi le aaye, jo unhein bohat pasand hai.'
  };
  const LABELS = { easy: 'Easy: short everyday words', standard: 'Standard paragraph', numbers: 'Numbers and punctuation', roman: 'Roman Urdu', custom: 'My own text (paste below)' };
  const words = s => String(s).trim().split(/\s+/).filter(Boolean);

  /**
   * Score typed text against the passage, word by word (a missed or extra letter only spoils its own word).
   * seconds: time taken. done: the typing is finished (the last word is judged even if short).
   */
  function score(passage, typed, seconds, done) {
    const P = words(passage), T = words(typed);
    const trailing = /\s$/.test(typed);
    const judged = done || trailing ? T.length : Math.max(0, T.length - 1); // the word being typed is not judged yet
    let goodWords = 0, goodChars = 0, letters = 0, rightLetters = 0;
    const wrong = [];
    for (let i = 0; i < judged; i++) {
      const t = T[i], p = P[i];
      letters += t.length;
      if (p !== undefined) for (let k = 0; k < t.length; k++) if (t[k] === p[k]) rightLetters++;
      if (t === p) { goodWords++; goodChars += t.length + (i < T.length - 1 || trailing ? 1 : 0); } // count the space typed after it
      else wrong.push({ n: i + 1, want: p === undefined ? '(extra word)' : p, got: t });
    }
    const typedChars = typed.replace(/\s+$/, '').length;
    const min = seconds / 60;
    return {
      judged, goodWords, wrong,
      wpm: min > 0 ? goodChars / 5 / min : NaN,
      raw: min > 0 ? typedChars / 5 / min : NaN,
      accuracy: letters ? rightLetters / letters * 100 : NaN,
      totalWords: P.length
    };
  }

  // ---- live timing: first key press to the last one ----
  const clock = { now: () => (typeof performance !== 'undefined' && performance.now ? performance.now() : Date.now()) };
  const live = { start: null, last: null };
  /** Called on every change of the typing box (by the page; by tests with a fake clock). */
  function keystroke(value) {
    const t = clock.now();
    if (!String(value || '').length) { live.start = null; live.last = null; return; }
    if (live.start === null) live.start = t;
    live.last = t;
  }
  if (typeof document !== 'undefined' && document.addEventListener) {
    document.addEventListener('input', e => { if (e.target && e.target.id === 'f_typed') keystroke(e.target.value); }, true);
  }
  let tick = null;
  function scheduleTick(on) {
    if (typeof window === 'undefined' || !window.SmallRuntime || typeof setTimeout !== 'function') return;
    clearTimeout(tick);
    if (on) tick = setTimeout(() => window.SmallRuntime.run(), 250);
  }
  const mmss = s => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;

  const spec = {
    inputs: [
      { id: 'passage', label: 'Passage', type: 'select', value: 'standard', options: Object.keys(LABELS).map(k => ({ value: k, label: LABELS[k] })) },
      { id: 'custom', label: 'Your own text (for "My own text")', type: 'textarea', rows: 3, value: '' },
      { id: 'typed', label: 'Type the passage here (clear this box to start again)', type: 'textarea', rows: 5, value: '', noSave: true, wide: true },
      { id: 'seconds', label: 'Time taken in seconds (optional: leave blank to use the live clock)', type: 'number', value: '' }
    ],
    compute(v) {
      const key = String(v.passage);
      L.choice(LABELS, key, 'passage');
      const passage = (key === 'custom' ? String(v.custom || '') : PASSAGES[key]).replace(/\s+/g, ' ').trim();
      if (!passage) L.fail('Paste your own text in the box, or choose one of the passages.');
      if (passage.length > 5000) L.fail('Keep your own text under 5,000 characters.');
      if (words(passage).length < 3) L.fail('Your own text needs at least 3 words.');
      const typed = String(v.typed || '');
      if (typed.length > passage.length * 2 + 50) L.fail('You have typed far more than the passage: clear the box and start again.');
      const sRaw = String(v.seconds === undefined || v.seconds === null ? '' : v.seconds).trim();
      const manual = sRaw ? L.num(sRaw, 'The time taken', { min: 1, max: 3600 }) : null;
      const P = words(passage);
      const T = words(typed);
      const finished = T.length > P.length || (T.length === P.length && T[T.length - 1].length >= P[P.length - 1].length);
      const items = [{ label: 'Passage', value: `${P.length} words, ${passage.length} characters` }];
      if (!typed.trim()) {
        live.start = null; live.last = null; scheduleTick(false);
        return { items: [{ label: 'Ready', value: 'Start typing the passage below in the box: the clock starts at your first key' }].concat(items), text: passage, note: 'The passage is above in the copy box: read it from there as you type.' };
      }
      let secs = manual;
      if (secs === null && live.start !== null) secs = ((finished ? live.last : clock.now()) - live.start) / 1000;
      const sc = score(passage, typed, secs || 0, finished || manual !== null);
      scheduleTick(manual === null && live.start !== null && !finished);
      const timed = secs !== null && secs >= 1;
      const res = [
        { label: finished || manual !== null ? 'Your speed' : 'Speed so far', value: timed ? `${L.fmt(sc.wpm, 0)} WPM` : 'Keep typing (timing needs at least a second)', highlight: true },
        { label: 'Accuracy', value: Number.isFinite(sc.accuracy) ? L.pct(sc.accuracy, 1) : '—' },
        { label: 'Raw speed (all typed)', value: timed ? `${L.fmt(sc.raw, 0)} WPM` : '—' },
        { label: 'Words right', value: `${sc.goodWords} of ${sc.judged} typed (${sc.totalWords} in the passage)` },
        { label: 'Time', value: secs === null ? 'Not timed: type the seconds, or type in the box to use the live clock' : `${mmss(secs)}${manual !== null ? ' (as you entered)' : finished ? ' (finished)' : ''}` }
      ];
      return Object.assign({ items: res.concat(items), text: passage,
        bars: [{ label: 'Progress', value: Math.min(T.length, P.length), max: P.length, display: `${Math.min(T.length, P.length)} of ${P.length} words` }],
        note: 'Words per minute counts a word as 5 characters, including spaces. A wrong word spoils only itself, not the rest. Reloading the page or clearing the box starts again.' },
      sc.wrong.length ? { table: { caption: 'Words to practise', columns: ['Word #', 'Should be', 'You typed'], rows: sc.wrong.map(w => [w.n, w.want, w.got]) } } : {});
    }
  };
  /** For tests: forget the live timing. */
  function resetForTest() { live.start = null; live.last = null; }
  return { meta, spec, score, keystroke, clock, resetForTest, PASSAGES };
});
