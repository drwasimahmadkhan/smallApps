const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, generate } = require('./logic.js');
const run = o => spec.compute(Object.assign({ op: 'add', count: '20', min: '1', max: '20', negative: false, seed: '1' }, o));
// Check each answer by redoing the sum from the question text (independent of the generator).
function check(rows) {
  for (const [, q, ans] of rows) {
    const m = /^\(?(-?[\d,]+)\)? ([+−×÷]) \(?(-?[\d,]+)\)?$/.exec(q);
    const a = Number(m[1].replace(/,/g, '')), b = Number(m[3].replace(/,/g, '')), want = Number(ans.replace(/,/g, ''));
    const got = { '+': a + b, '−': a - b, '×': a * b, '÷': a / b }[m[2]];
    assert.equal(got, want, q + ' = ' + ans);
  }
}

test('with smallest = largest = 3 every addition is 3 + 3 = 6', () => {
  const r = run({ min: '3', max: '3', count: '4' });
  assert.deepEqual(r.table.rows.map(x => x[1] + ' = ' + x[2]), ['3 + 3 = 6', '3 + 3 = 6', '3 + 3 = 6', '3 + 3 = 6']);
  assert.match(r.text, /^Addition worksheet 1 {3}Name: _+ {3}Score: ____ \/ 4\n\n1\)  3 \+ 3 = ______/);
  assert.match(r.text, /----- Answers -----\n1\)  3 \+ 3 = 6/);
});
test('every answer is right for all four operations and the mix', () => {
  for (const op of ['add', 'sub', 'mul', 'div', 'mixed']) check(run({ op, count: '50', max: '12', seed: '7' }).table.rows);
});
test('subtraction never goes negative unless allowed; division is always whole', () => {
  const sub = run({ op: 'sub', count: '100', min: '0', max: '50', seed: '3' }).table.rows;
  assert.ok(sub.every(r => !r[2].startsWith('-')));
  const neg = run({ op: 'sub', count: '100', min: '0', max: '50', seed: '3', negative: true }).table.rows;
  assert.ok(neg.some(r => r[2].startsWith('-')));
  const div = generate('div', 100, 0, 10, 5, false);
  assert.ok(div.every(q => q.b !== 0 && Number.isInteger(q.a / q.b)));
});
test('the same worksheet number gives the same sheet; another number a different one', () => {
  assert.equal(run({ seed: '42' }).text, run({ seed: '42' }).text);
  assert.notEqual(run({ seed: '42' }).text, run({ seed: '43' }).text);
  const big = run({ count: '100', min: '1', max: '100' }).table.rows.map(r => r[1]);
  assert.equal(new Set(big).size, 100); // no repeats when the range allows it
});
test('negative numbers are shown in brackets: (−5) style keeps the sign clear', () => {
  const r = run({ op: 'add', min: '-5', max: '-5', count: '1' });
  assert.equal(r.table.rows[0][1], '(-5) + (-5)');
  assert.equal(r.table.rows[0][2], '-10');
});
test('refuses zero questions, backwards ranges, 0-only division, text and decimals', () => {
  assert.throws(() => run({ count: '0' }), /at least 1/);
  assert.throws(() => run({ count: '101' }), /at most 100/);
  assert.throws(() => run({ min: '20', max: '1' }), /at least the smallest/);
  assert.throws(() => run({ op: 'div', min: '0', max: '0' }), /other than 0/);
  assert.throws(() => run({ max: 'ten' }), /valid number/);
  assert.throws(() => run({ max: '9.5' }), /whole number/);
  assert.throws(() => run({ op: 'power' }), /Choose a valid kind of question/);
});
