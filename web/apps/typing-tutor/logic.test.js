const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, LESSONS, score, marked, clock, reset } = require('./logic.js');
const base = { lesson: 'custom', custom: 'asdf jkl;', typed: '', seconds: '' };
const run = o => spec.compute(Object.assign({}, base, o));
let now = 0;
clock.now = () => now;

test('scoring by hand: "asdf jkk;" for "asdf jkl;" in 6 s', () => {
  // 9 typed, 1 wrong: accuracy 8/9 = 88.9%; 0.1 min: gross (9/5)/0.1 = 18 wpm, net 18 - 1/0.1 = 8 wpm
  const s = score('asdf jkl;', 'asdf jkk;', 6);
  assert.deepEqual([s.n, s.correct, s.errors, s.gross, s.net, s.done], [9, 8, 1, 18, 8, true]);
  const r = run({ typed: 'asdf jkk;', seconds: '6' });
  assert.deepEqual(r.items.map(i => i.value), ['9 of 9 characters', '8 net (18 gross)', '88.9% (1 error)', '6.0 s, as entered', 'l ×1']);
  assert.equal(r.text, 'asdf jkl;\n       ^');
  assert.deepEqual(r.table.rows, [['l', 1]]);
});

test('each early lesson uses only the keys taught so far', () => {
  for (const k of ['fj', 'home', 'homeplus', 'top', 'bottom', 'numbers']) {
    const allowed = new Set((LESSONS[k].keys + ' ').split(''));
    for (const c of LESSONS[k].text) assert.ok(allowed.has(c), `lesson ${k} uses "${c}"`);
  }
  assert.equal(LESSONS.fj.text.length, 65); // 48 letters in 18 groups + 17 spaces
  // the sentence lesson has every letter of the alphabet
  const letters = new Set(LESSONS.sentences.text.toLowerCase().replace(/[^a-z]/g, ''));
  assert.equal(letters.size, 26);
});

test('live timing starts at the first key and stops at the last (test clock)', () => {
  reset();
  now = 100000; run({ lesson: 'fj', typed: 'f' });
  now = 101500;
  assert.equal(run({ lesson: 'fj', typed: 'fff' }).items[1].value, '—'); // under 2 s: too short to time
  now = 130000;
  const done = run({ lesson: 'fj', typed: LESSONS.fj.text });
  // 65 characters in 30 s: (65 / 5) / 0.5 min = 26 wpm, no errors
  assert.deepEqual([done.items[0].label, done.items[1].value, done.items[3].value], ['Lesson finished', '26 net (26 gross)', '30.0 s, timed from your first key']);
  now = 140000;
  assert.equal(run({ lesson: 'fj', typed: LESSONS.fj.text }).items[1].value, '26 net (26 gross)'); // clock stopped at the end
  // pasted or restored text is not timed
  reset();
  assert.match(run({ lesson: 'fj', typed: 'fff jjj' }).items[3].value, /^not timed/);
  run({ lesson: 'fj', typed: '' });
});

test('extra characters, line breaks and the next keys to type', () => {
  const s = score('ab', 'abcd', 10);
  assert.equal(s.errors, 2);
  assert.equal(marked('ab', s.marks), 'ab\n  ^^\n(2 extra characters typed past the end)');
  const r = run({ custom: 'one\ntwo  three', typed: 'one\ntw', seconds: '5' });
  assert.equal(r.items[0].value, '6 of 13 characters; next: "o three"');
  assert.equal(r.items[2].value, '100.0% (0 errors)');
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => run({ lesson: 'advanced' }), /Choose a valid lesson/);
  assert.throws(() => run({ custom: '   ' }), /your own practice text/);
  assert.throws(() => run({ typed: 'asdf', seconds: 'abc' }), /valid number for the time taken/);
  assert.throws(() => run({ typed: 'asdf', seconds: '0' }), /at least 1/);
  assert.throws(() => run({ custom: 'a'.repeat(5001) }), /under 5000 characters/);
});
