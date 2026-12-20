const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, score, keystroke, clock, resetForTest } = require('./logic.js');
const P = 'the cat sat on the mat'; // 6 words, 22 characters
const base = { passage: 'custom', custom: P, typed: '', seconds: '' };
const run = o => spec.compute(Object.assign({}, base, o));
const item = (r, label) => (r.items.find(i => i.label === label) || {}).value;
let now = 0;
clock.now = () => now;

test('perfect run by hand: 22 characters in 6 s = 4.4 words in 0.1 min = 44 WPM, 100% accurate', () => {
  const r = run({ typed: P, seconds: '6' });
  assert.equal(item(r, 'Your speed'), '44 WPM');
  assert.equal(item(r, 'Raw speed (all typed)'), '44 WPM');
  assert.equal(item(r, 'Accuracy'), '100.0%');
  assert.equal(item(r, 'Words right'), '6 of 6 typed (6 in the passage)');
  assert.equal(r.table, undefined);
});

test('one wrong word costs only itself: (22 − 4) / 5 / 0.1 = 36 WPM; 15 of 17 letters = 88.2%', () => {
  const r = run({ typed: 'the cat sta on the mat', seconds: '6' });
  assert.equal(item(r, 'Your speed'), '36 WPM');
  assert.equal(item(r, 'Raw speed (all typed)'), '44 WPM');
  assert.equal(item(r, 'Accuracy'), '88.2%');
  assert.deepEqual(r.table.rows, [[3, 'sat', 'sta']]);
  assert.deepEqual(run({ typed: P + ' too', seconds: '6' }).table.rows, [[7, '(extra word)', 'too']]);
});

test('live clock from the first key: the word being typed is not judged yet', () => {
  resetForTest();
  now = 1000; keystroke('t');
  now = 4000;
  const mid = run({ typed: 'the cat s' }); // "the " + "cat " = 8 characters in 3 s: 1.6 words / 0.05 min = 32 WPM
  assert.equal(item(mid, 'Speed so far'), '32 WPM');
  assert.equal(item(mid, 'Words right'), '2 of 2 typed (6 in the passage)');
  now = 7000; keystroke(P);
  now = 60000; // waiting after finishing does not count
  const done = run({ typed: P });
  assert.equal(item(done, 'Your speed'), '44 WPM');
  assert.equal(item(done, 'Time'), '0:06 (finished)');
  keystroke(''); // clearing the box starts again
  assert.match(run({ typed: '' }).items[0].value, /Start typing/);
  assert.equal(score(P, 'the cat sat on the ma', 6, false).judged, 5); // "ma" is not finished
});

test('built-in passages work and untimed typing still shows accuracy', () => {
  resetForTest();
  const r = run({ passage: 'roman', typed: 'Aaj subah mausam', seconds: '' });
  assert.equal(item(r, 'Passage'), '36 words, 186 characters');
  assert.equal(item(r, 'Accuracy'), '100.0%');
  assert.match(item(r, 'Time'), /Not timed/);
});

test('refuses bad times and unusable text with a friendly message', () => {
  assert.throws(() => run({ typed: 'the', seconds: '0' }), /at least 1/);
  assert.throws(() => run({ typed: 'the', seconds: 'ten' }), /valid number/);
  assert.throws(() => run({ custom: '' }), /Paste your own text/);
  assert.throws(() => run({ custom: 'two words' }), /at least 3 words/);
  assert.throws(() => run({ passage: 'hard' }), /valid passage/);
});
