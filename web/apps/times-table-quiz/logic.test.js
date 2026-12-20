const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const { spec, readTables, makeQuiz, clock } = app;
const base = {};
for (const i of spec.inputs) base[i.id] = i.value;
let now = 0;
clock.now = () => now;
const run = o => spec.compute(Object.assign({}, base, o));

test('tables are read from ranges and lists', () => {
  assert.deepEqual(readTables('2-5'), [2, 3, 4, 5]);
  assert.deepEqual(readTables('7, 8 3'), [3, 7, 8]);
  assert.deepEqual(readTables('12'), [12]);
});

test('questions use only the chosen tables, never repeat a fact before all are used, and answers are a × b', () => {
  const qs = makeQuiz([7], 10, 10, 5);
  assert.deepEqual(qs.map(q => q.b).sort((x, y) => x - y), [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]); // 7 × 1 to 7 × 10, each once
  for (const q of qs) { assert.equal(q.a, 7); assert.equal(q.ans, 7 * q.b); }
  assert.deepEqual(makeQuiz([3, 4], 12, 30, 9), makeQuiz([3, 4], 12, 30, 9)); // same quiz number, same quiz
  assert.equal(new Set(makeQuiz([3, 4], 12, 24, 9).map(q => q.a + 'x' + q.b)).size, 24);
});

test('timed run by hand: 3 right in 10 s, then time runs out; a fix after the limit is late and not counted', () => {
  now = 1e6;
  const qs = makeQuiz(readTables('2-9'), 10, 20, 1);
  const ans = qs.map(q => q.ans);
  let r = run({});
  assert.match(r.items[0].value, /^Ready: you have 2:00/);
  run({ answers: String(ans[0]) });                                  // clock starts at 1,000,000 ms
  now += 10000;
  r = run({ answers: ans.slice(0, 3).join('\n') + '\n' + (ans[3] + 1) });
  assert.equal(r.items[0].value, '0:10 gone, 1:50 left');
  assert.equal(r.items[1].value, '3 / 20 so far, 4 answered');
  assert.equal(r.items[2].value, '2.5 seconds per question');        // 10 s / 4 answers
  assert.match(r.text.split('\n')[3], /✗$/);
  now += 200000;                                                      // 3:30 after the start: past the 2:00 limit
  r = run({ answers: ans.slice(0, 5).join('\n') });                  // fixes Q4 and adds Q5 too late
  assert.equal(r.items[0].value, "Time's up! 3 answered in time");
  assert.equal(r.items[1].value, '3 / 20 (15%)');
  assert.deepEqual(r.table.rows[0], [4, `${qs[3].a} × ${qs[3].b}`, `${ans[3]} (after time)`, ans[3]]);
});

test('untimed run: all 5 right in 20 s = 5 / 5 (100%), 4.0 seconds per question', () => {
  now = 5e6;
  const o = { tables: '6', count: '5', limit: '0', seed: '3' };
  const ans = makeQuiz([6], 10, 5, 3).map(q => q.ans);
  run(Object.assign({ answers: String(ans[0]) }, o));
  now += 20000;
  const r = run(Object.assign({ answers: ans.join('\n') }, o));
  assert.equal(r.items[0].value, 'Finished in 0:20');
  assert.equal(r.items[1].value, '5 / 5 (100%)');
  assert.equal(r.items[2].value, '4.0 seconds per question');
  assert.equal(r.table.caption, 'All correct!');
  // clearing the answers starts a fresh attempt
  assert.match(run(Object.assign({ answers: '' }, o)).items[0].value, /^Ready/);
});

test('refuses bad settings and answers with a friendly message', () => {
  assert.throws(() => run({ tables: '' }), /Choose the tables/);
  assert.throws(() => run({ tables: '5-2' }), /smaller number first/);
  assert.throws(() => run({ tables: '25' }), /1 to 20/);
  assert.throws(() => run({ tables: 'seven' }), /not a table number/);
  assert.throws(() => run({ count: '0' }), /at least 1/);
  assert.throws(() => run({ limit: '-5' }), /at least 0/);
  assert.throws(() => run({ upto: '15' }), /Choose a valid range/);
  assert.throws(() => run({ answers: 'abc' }), /valid number for the answer to question 1/);
  assert.throws(() => run({ count: '2', answers: '1\n2\n3' }), /only 2 questions/);
});
