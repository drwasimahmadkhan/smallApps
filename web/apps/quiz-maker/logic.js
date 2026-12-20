(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'quiz-maker',
    name: 'Quiz Maker',
    tagline: 'Create multiple-choice quizzes and take them',
    features: ['Write questions in plain text and mark the right option with a *', 'Get a question paper without answers, an answer key, and a share code',
      'Take a quiz by pasting its code: the questions show without the answers', 'Type your answers like b a d c; see your score, percentage and each mistake with the right answer when you finish',
      'Works offline: the whole quiz travels inside the code, nothing is uploaded']
  };

  const MAX_Q = 100, MAX_TEXT = 20000;
  const LETTERS = 'abcdef';
  const PREFIX = 'QZ1-';

  /** Read the author's text: a question line, then 2-6 option lines "a) ..." with * before the right one. */
  function parseQuiz(text) {
    const src = String(text === undefined || text === null ? '' : text);
    if (src.length > MAX_TEXT) L.fail(`The quiz is too long (at most ${MAX_TEXT.toLocaleString('en-US')} characters).`);
    const qs = [];
    let cur = null;
    const finish = () => {
      if (!cur) return;
      const n = qs.length + 1;
      if (cur.options.length < 2) L.fail(`Question ${n} ("${cur.q.slice(0, 40)}") needs at least 2 options, like a) ... and b) ...`);
      const stars = cur.options.filter(o => o.correct).length;
      if (stars === 0) L.fail(`Question ${n} ("${cur.q.slice(0, 40)}") has no right answer: put * before the correct option, like *b) Islamabad (or * at the end of it).`);
      if (stars > 1) L.fail(`Question ${n} ("${cur.q.slice(0, 40)}") has ${stars} options marked with *; mark only one.`);
      qs.push({ q: cur.q, options: cur.options.map(o => o.text), answer: cur.options.findIndex(o => o.correct) });
      cur = null;
    };
    L.lines(src).forEach((raw, li) => {
      const line = raw.trim();
      if (!line) return;
      const opt = /^(\*?)\s*([A-Fa-f])\s*[).:]\s*(\*?)\s*(.*)$/.exec(line);
      if (opt && cur && !(cur.options.length === 0 && opt[2].toLowerCase() !== 'a' && !opt[1] && !opt[3])) {
        const letter = opt[2].toLowerCase();
        const expect = LETTERS[cur.options.length];
        if (cur.options.length >= 6) L.fail(`Line ${li + 1}: a question can have at most 6 options (a to f).`);
        if (letter !== expect) L.fail(`Line ${li + 1}: expected option ${expect}) next, found ${letter}).`);
        let t = opt[4].trim();
        const tail = /\s\*$/.test(t) || t === '*';
        if (tail) t = t.replace(/\s*\*$/, '');
        if (!t) L.fail(`Line ${li + 1}: option ${letter}) is empty.`);
        if (t.length > 200) L.fail(`Line ${li + 1}: an option can be at most 200 characters.`);
        cur.options.push({ text: t, correct: !!(opt[1] || opt[3] || tail) });
        return;
      }
      if (/^\*/.test(line)) L.fail(`Line ${li + 1}: a * must be followed by an option letter, like *b) Islamabad.`);
      finish();
      if (qs.length >= MAX_Q) L.fail(`At most ${MAX_Q} questions in one quiz.`);
      const q = line.replace(/^(?:Q(?:uestion)?\s*)?\d+\s*[).:-]\s*/i, '').trim();
      if (!q) L.fail(`Line ${li + 1}: the question is empty.`);
      if (q.length > 400) L.fail(`Line ${li + 1}: a question can be at most 400 characters.`);
      cur = { q, options: [] };
    });
    finish();
    if (!qs.length) L.fail('Write at least one question with its options.');
    return qs;
  }

  // ---- share code: JSON -> UTF-8 -> base64url, with a checksum; answers are lightly scrambled ----
  function hash(s) { let h = 2166136261; for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619) >>> 0; } return h >>> 0; }
  function toB64(str) {
    const bytes = new TextEncoder().encode(str);
    let bin = '';
    for (let i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
    return btoa(bin).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
  }
  function fromB64(s) {
    const t = s.replace(/-/g, '+').replace(/_/g, '/');
    const bin = atob(t + '='.repeat((4 - t.length % 4) % 4));
    const bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    return new TextDecoder('utf-8', { fatal: true }).decode(bytes);
  }
  const scramble = (q, a, n) => (a + hash(q) % n) % n;
  const unscramble = (q, s, n) => ((s - hash(q) % n) % n + n) % n;

  function encode(title, qs) {
    const body = JSON.stringify({ t: title, q: qs.map(x => [x.q, x.options, scramble(x.q, x.answer, x.options.length)]) });
    return PREFIX + toB64(body) + '.' + hash(body).toString(36).padStart(7, '0'); // fixed-length checksum, so text pasted after the code is ignored
  }

  function decode(text) {
    const s = String(text === undefined || text === null ? '' : text);
    const m = /QZ1-([A-Za-z0-9_-]+)\.([0-9a-z]{7})/.exec(s.replace(/\s+/g, '')); // spaces and line breaks from chat apps are dropped
    if (!m && /QZ1-/.test(s)) L.fail('The quiz code is damaged or cut short: copy the whole code again.');
    if (!m) L.fail('Paste a quiz code that starts with QZ1- (make one with "Write a quiz").');
    let body, data;
    try { body = fromB64(m[1]); data = JSON.parse(body); } catch (e) { L.fail('The quiz code is damaged or cut short: copy the whole code again.'); }
    if (hash(body).toString(36).padStart(7, '0') !== m[2]) L.fail('The quiz code is damaged or cut short: copy the whole code again.');
    if (!data || !Array.isArray(data.q) || !data.q.length || data.q.length > MAX_Q) L.fail('The quiz code does not hold a valid quiz.');
    const qs = data.q.map(x => {
      if (!Array.isArray(x) || typeof x[0] !== 'string' || !Array.isArray(x[1]) || x[1].length < 2 || x[1].length > 6 || x[1].some(o => typeof o !== 'string') || !Number.isInteger(x[2])) L.fail('The quiz code does not hold a valid quiz.');
      return { q: x[0], options: x[1], answer: unscramble(x[0], x[2], x[1].length) };
    });
    return { title: typeof data.t === 'string' ? data.t.slice(0, 100) : '', qs };
  }

  /** Answers like "b a d", "1b 2a 3d", "bad" or "b, -, d" (- or ? skips). One per question, in order. */
  function readAnswers(text, qs) {
    const s = String(text === undefined || text === null ? '' : text).toLowerCase().replace(/\b\d+\s*[).:]?\s*/g, ' ');
    const marks = s.replace(/[\s,;/|]+/g, '').split('');
    if (marks.length > qs.length) L.fail(`You gave ${marks.length} answers but the quiz has ${qs.length} questions.`);
    return marks.map((c, i) => {
      if (c === '-' || c === '?' || c === '_') return null;
      const k = LETTERS.indexOf(c);
      if (k < 0) L.fail(`Answer ${i + 1} ("${c}") is not an option letter. Use a to ${LETTERS[qs[i].options.length - 1]}, or - to skip.`);
      if (k >= qs[i].options.length) L.fail(`Question ${i + 1} has only options a to ${LETTERS[qs[i].options.length - 1]}; "${c}" is not one of them.`);
      return k;
    });
  }

  function paper(title, qs) {
    return (title ? title + '\n\n' : '') + qs.map((x, i) => `${i + 1}. ${x.q}\n` + x.options.map((o, k) => `   ${LETTERS[k]}) ${o}`).join('\n')).join('\n\n');
  }
  const opt = (x, k) => `${LETTERS[k]}) ${x.options[k]}`;

  const SAMPLE = '1. What is the capital of Pakistan?\na) Lahore\n*b) Islamabad\nc) Karachi\nd) Peshawar\n\n2. Which gas do plants take in for photosynthesis?\na) Oxygen\nb) Nitrogen\n*c) Carbon dioxide\n\n3. 7 × 8 = ?\na) 54\n*b) 56\nc) 64\nd) 48';

  const spec = {
    inputs: [
      { id: 'mode', label: 'What do you want to do?', type: 'select', value: 'make', options: [{ value: 'make', label: 'Write a quiz (get the paper, answer key and share code)' }, { value: 'take', label: 'Take a quiz from a code' }] },
      { id: 'title', label: 'Quiz title (for writing)', type: 'text', value: 'General knowledge – Class 5' },
      { id: 'quiz', label: 'Questions (for writing)', type: 'textarea', rows: 10, wide: true, value: SAMPLE,
        help: 'A question on one line, then its options a) b) c) ... (2 to 6). Put * before the right option, like *b) Islamabad. Leave a blank line between questions.' },
      { id: 'code', label: 'Quiz code (for taking)', type: 'textarea', rows: 3, wide: true, value: '', placeholder: 'QZ1-…', help: 'Paste the code you were sent. Write a quiz first to make one.' },
      { id: 'answers', label: 'Your answers (for taking)', type: 'text', value: '', placeholder: 'e.g. b c a  (or 1b 2c 3a; - to skip)', wide: true },
      { id: 'finished', label: 'I have finished: show my score and the right answers', type: 'checkbox', value: false }
    ],
    compute(v) {
      const mode = v.mode === undefined || v.mode === '' ? 'make' : v.mode;
      L.choice({ make: 1, take: 1 }, mode, 'mode');
      if (mode === 'make') {
        const title = String(v.title || '').trim().slice(0, 100);
        const qs = parseQuiz(v.quiz);
        const code = encode(title, qs);
        return {
          items: [
            { label: 'Questions', value: String(qs.length) },
            { label: 'Options per question', value: [...new Set(qs.map(x => x.options.length))].sort().join(' or ') },
            { label: 'Share code', value: `${code.length.toLocaleString('en-US')} characters, below with the question paper` }
          ],
          text: `Share code (paste it into Quiz Maker, "Take a quiz from a code"):\n${code}\n\n----- Question paper -----\n${paper(title, qs)}`,
          table: { caption: 'Answer key', columns: ['#', 'Question', 'Right answer'], rows: qs.map((x, i) => [i + 1, x.q, opt(x, x.answer)]) },
          note: 'The answers inside the code are scrambled so they are not visible at a glance, but this is not a lock: a determined person could decode them. Use it for practice and class quizzes, not for exams that count.'
        };
      }
      const { title, qs } = decode(v.code);
      const ans = readAnswers(v.answers, qs);
      const answered = ans.filter(a => a !== null).length;
      const head = [{ label: title || 'Quiz', value: `${qs.length} question${qs.length === 1 ? '' : 's'}` }, { label: 'Answered', value: `${answered} of ${qs.length}` }];
      if (!v.finished) {
        return {
          items: head.concat([{ label: 'Next', value: answered < qs.length ? `Answer question ${qs.findIndex((x, i) => ans[i] === undefined || ans[i] === null) + 1}, then tick "I have finished"` : 'Tick "I have finished" to see your score' }]),
          text: paper(title, qs)
        };
      }
      const right = qs.map((x, i) => ans[i] === x.answer);
      const score = right.filter(Boolean).length;
      const pctv = score / qs.length * 100;
      const wrong = qs.map((x, i) => ({ x, i })).filter(({ i }) => !right[i]);
      return {
        items: [
          { label: 'Score', value: `${score} / ${qs.length} (${L.fmtSmart(L.round(pctv, 1))}%)`, highlight: true },
          ...head.slice(1),
          { label: 'To review', value: wrong.length ? wrong.map(({ i }) => `Q${i + 1}`).join(', ') : 'Nothing: all correct!' }
        ],
        bars: [{ label: 'Correct', value: score, max: qs.length, display: `${score}` }, { label: 'Wrong or skipped', value: qs.length - score, max: qs.length, display: `${qs.length - score}` }],
        table: { caption: 'Your answers', columns: ['#', 'Question', 'Your answer', 'Right answer', 'Result'],
          rows: qs.map((x, i) => [i + 1, x.q, ans[i] === undefined || ans[i] === null ? '(skipped)' : opt(x, ans[i]), opt(x, x.answer), right[i] ? '✓' : '✗']) }
      };
    }
  };
  return { meta, spec, parseQuiz, encode, decode, readAnswers };
});
