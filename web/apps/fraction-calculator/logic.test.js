const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, parse, decimal, show } = require('./logic.js');
const run = (a, op, b) => spec.compute({ a, op, b });

test('1/2 + 1/3 = 3/6 + 2/6 = 5/6 = 0.8(3)', () => {
  const r = run('1/2', 'add', '1/3');
  assert.equal(r.items[0].value, '5/6');
  assert.equal(r.items[2].value, '0.8(3)');
  assert.equal(r.items[3].value, '83.(3)%');
  assert.match(r.text, /Lowest common denominator of 2 and 3 is 6\./);
});

test('2 1/3 - 3 1/2 = 7/3 - 7/2 = 14/6 - 21/6 = -7/6 = -1 1/6', () => {
  const r = run('2 1/3', 'sub', '3 1/2');
  assert.equal(r.items[0].value, '-7/6');
  assert.equal(r.items[1].value, '-1 1/6');
  assert.equal(r.items[2].value, '-1.1(6)');
});

test('multiply and divide: 2/3 x 9/4 = 18/12 = 3/2; 3/4 / 1 1/2 = 3/4 x 2/3 = 1/2', () => {
  const m = run('2/3', 'mul', '9/4');
  assert.equal(m.items[0].value, '3/2');
  assert.equal(m.items[1].value, '1 1/2');
  assert.match(m.text, /Simplify: 18\/12 = 3\/2 \(divide top and bottom by 6\)/);
  const d = run('3/4', 'div', '1 1/2');
  assert.equal(d.items[0].value, '1/2');
  assert.equal(d.items[3].value, '50%');
});

test('parsing decimals, negatives and big values exactly', () => {
  assert.equal(show(parse('0.75', 'x')), '3/4');
  assert.equal(show(parse('-2.5', 'x')), '-5/2');
  assert.equal(show(parse('-1 1/2', 'x')), '-3/2');
  assert.equal(show(parse('6/8', 'x')), '3/4');
  assert.equal(decimal(parse('1/7', 'x')), '0.(142857)');
  // (10^12 - 1)/10^11 squared = (10^24 - 2x10^12 + 1)/10^22, exact with whole-number arithmetic
  assert.equal(run('999999999999/100000000000', 'mul', '999999999999/100000000000').items[0].value, '999999999998000000000001/1' + '0'.repeat(22));
  assert.equal(run('1/3', 'sub', '1/3').items[0].value, '0');
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => run('1/0', 'add', '1/2'), /denominator cannot be 0/);
  assert.throws(() => run('1/2', 'div', '0/5'), /cannot divide by zero/);
  assert.throws(() => run('abc', 'add', '1/2'), /is not a fraction/);
  assert.throws(() => run('1/2/3', 'add', '1/2'), /is not a fraction/);
  assert.throws(() => run('', 'add', '1/2'), /Enter First fraction/);
  assert.throws(() => run('1234567890123/2', 'add', '1/2'), /too long/);
  assert.throws(() => run('1/2', 'pow', '1/2'), /Choose an operation/);
});
