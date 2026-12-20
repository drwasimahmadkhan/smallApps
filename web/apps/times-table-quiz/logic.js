(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'times-table-quiz',
    name: 'Times Table Quiz',
    tagline: 'Timed multiplication practice for kids',
    features: ['Pick the tables to practise (like 2-5 or 7, 8) and how far to go (up to 10, 12 or 20)', 'The clock starts with the first answer and ticks while the page is open',
      'Each answer is marked right or wrong as soon as it is typed; the right answers show at the end', 'Answers typed after the time limit are not counted, so the timer is fair',
      'Score, time taken, seconds per question, and the facts to practise again', 'Quiz number: the same number always gives the same questions']
  };

  /** "2-5, 7" -> [2, 3, 4, 5, 7] */
  function readTables(text) {
    const s = String(text === undefined || text === null ? '' : text).trim();
    if (!s) L.fail('Choose the tables to practise, like 2-5 or 7, 8.');
    const out = new Set();
    for (const part of s.split(/[,\s]+/).filter(Boolean)) {
      const m = /^(\d+)(?:-(\d+))?$/.exec(part);
      if (!m) L.fail(`"${part}" is not a table number. Write tables like 2-5 or 7, 8.`);
      const a = Number(m[1]), b = m[2] === undefined ? a : Number(m[2]);
      if (a < 1 || b > 20 || a > b) L.fail(`Tables must be from 1 to 20, smaller number first (got ${part}).`);
      for (let k = a; k <= b; k++) out.add(k);
    }
    return [...out].sort((x, y) => x - y);
  }

  /** Questions table × n for n = 1..upto, seeded; no fact repeats until every fact has been used. */
  function makeQuiz(tables, upto, count, seed) {
    const rand = L.rng(seed);
    const facts = [];
    for (const t of tables) for (let n = 1; n <= upto; n++) facts.push([t, n]);
    const out = [];
    let pool = [];
    while (out.length < count) {
      if (!pool.length) pool = L.shuffle(facts, rand);
      out.push(pool.pop());
    }
    return out.map(([a, b]) => ({ a, b, ans: a * b }));
  }

  // Timing lives in this page only: when each answer line was last changed, so fixing an answer
  // after the time is up counts as late.
  const clock = { now: () => Date.now() };
  let session = { key: null, start: null, at: [], val: [] };
  function track(key, given, now) {
    if (session.key !== key || !given.some(g => g !== null)) session = { key, start: null, at: [], val: [] };
    given.forEach((g, i) => {
      if (g === null) { delete session.at[i]; delete session.val[i]; return; }
      if (session.val[i] !== g) { if (session.start === null) session.start = now; session.at[i] = now; session.val[i] = g; }
    });
    return session;
  }

  let tick = null;
  function scheduleTick(on) {
    if (typeof window === 'undefined' || !window.SmallRuntime || typeof setTimeout !== 'function') return;
    clearTimeout(tick);
    if (on) tick = setTimeout(() => window.SmallRuntime.run(), 1000);
  }

  const mmss = ms => { const s = Math.floor(ms / 1000); return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`; };

  const spec = {
    inputs: [
      { id: 'tables', label: 'Tables to practise', type: 'text', value: '2-9', help: 'Like 2-5, or 7, 8, or 12.' },
      { id: 'upto', label: 'Up to', type: 'select', value: '10', options: [{ value: '10', label: '× 10' }, { value: '12', label: '× 12' }, { value: '20', label: '× 20' }] },
      { id: 'count', label: 'Number of questions', type: 'number', value: '20' },
      { id: 'limit', label: 'Time limit in seconds (0 = no limit)', type: 'number', value: '120' },
      { id: 'seed', label: 'Quiz number', type: 'number', value: '1', help: 'Change it for new questions.' },
      { id: 'answers', label: 'Answers (one per line, in order)', type: 'textarea', rows: 8, value: '', wide: true, placeholder: 'Type the answer to question 1 here, press Enter, then question 2…' }
    ],
    compute(v) {
      const tables = readTables(v.tables);
      const upto = L.choice({ 10: 10, 12: 12, 20: 20 }, v.upto === undefined || v.upto === '' ? '10' : String(v.upto), 'range');
      const count = L.num(v.count, 'Number of questions', { integer: true, min: 1, max: 100 });
      const limit = L.num(v.limit, 'Time limit', { integer: true, min: 0, max: 3600 });
      const seed = L.num(v.seed, 'Quiz number', { integer: true, min: 1, max: 999999 });
      const qs = makeQuiz(tables, upto, count, seed);
      const lines = String(v.answers === undefined || v.answers === null ? '' : v.answers).split(/\r?\n/);
      while (lines.length && lines[lines.length - 1].trim() === '') lines.pop();
      if (lines.length > count) L.fail(`There are ${lines.length} answer lines but only ${count} questions: remove the extra lines.`);
      const given = qs.map((q, i) => {
        const t = (lines[i] || '').trim();
        if (!t) return null;
        return L.num(t, `the answer to question ${i + 1}`, { min: 0, max: 1e6 });
      });
      const now = clock.now();
      const s = track(`${tables.join(',')}|${upto}|${count}|${seed}`, given, now);
      const answered = given.filter(g => g !== null).length;
      const allDone = answered === count;
      const end = allDone ? Math.max.apply(null, s.at.filter(x => x !== undefined)) : now;
      const elapsed = s.start === null ? 0 : end - s.start;
      const timeUp = limit > 0 && s.start !== null && now - s.start >= limit * 1000;
      const inTime = i => limit === 0 || (s.at[i] !== undefined && s.at[i] - s.start <= limit * 1000);
      const over = allDone || timeUp;
      scheduleTick(s.start !== null && !over);
      const mark = (q, i) => (given[i] === null ? '' : given[i] === q.ans ? (inTime(i) ? '✓' : '✓ (late)') : '✗');
      const right = qs.filter((q, i) => given[i] === q.ans && inTime(i)).length;
      const usedMs = limit > 0 ? Math.min(elapsed, limit * 1000) : elapsed;
      let status;
      if (s.start === null) status = limit ? `Ready: you have ${mmss(limit * 1000)}. The clock starts with your first answer.` : 'Ready: the clock starts with your first answer.';
      else if (allDone && !(limit && elapsed > limit * 1000)) status = `Finished in ${mmss(elapsed)}${limit ? ` (limit ${mmss(limit * 1000)})` : ''}`;
      else if (timeUp) status = `Time's up! ${qs.filter((q, i) => given[i] !== null && inTime(i)).length} answered in time`;
      else status = `${mmss(elapsed)} gone` + (limit ? `, ${mmss(limit * 1000 - elapsed + 999)} left` : '');
      const text = qs.map((q, i) => `${String(i + 1).padStart(2)}) ${q.a} × ${q.b} = ${given[i] === null ? '____' : given[i] + '  ' + mark(q, i)}`).join('\n');
      const missed = qs.map((q, i) => ({ q, i })).filter(({ q, i }) => given[i] !== q.ans || !inTime(i));
      const items = [
        { label: 'Clock', value: status, highlight: true },
        { label: 'Score', value: `${right} / ${count}` + (over ? ` (${L.fmtSmart(L.round(right / count * 100, 1))}%)` : ` so far, ${answered} answered`) },
        { label: 'Speed', value: answered && s.start !== null && usedMs > 0 ? `${L.fmt(usedMs / 1000 / Math.max(1, qs.filter((q, i) => given[i] !== null && inTime(i)).length), 1)} seconds per question` : '—' }
      ];
      const result = { items, text };
      if (over) {
        result.table = { caption: missed.length ? 'Practise these again' : 'All correct!', columns: ['#', 'Question', 'Your answer', 'Right answer'],
          rows: missed.length ? missed.map(({ q, i }) => [i + 1, `${q.a} × ${q.b}`, given[i] === null ? '(none)' : String(given[i]) + (given[i] === q.ans ? ' (after time)' : ''), q.ans]) : [['', 'Every answer right', '', '']] };
        result.note = 'Clear the answers (or change the quiz number) to try again.';
      } else result.note = 'The clock runs only while this page is open; reloading the page restarts it.';
      return result;
    }
  };
  return { meta, spec, readTables, makeQuiz, clock };
});
