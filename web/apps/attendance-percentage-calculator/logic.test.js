const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, toReach, canMiss, mustAttend } = require('./logic.js');
const run = o => spec.compute(Object.assign({ held: '40', attended: '26', required: '75', left: '20' }, o));

test('26 of 40 = 65%; 16 more in a row gives 42 / 56 = 75% exactly', () => {
  const r = run({});
  assert.equal(r.items[0].value, '65.00% (26 of 40)');
  assert.equal(toReach(40, 26, 75), 16);
  assert.equal(r.items[2].value, '16 classes (then 75.00%)');
  assert.equal(toReach(40, 26, 75.5), 18); // 0.245x >= 4.2 so x >= 17.14: 43/57 = 75.44% is short, 44/58 = 75.86%
});
test('with 20 classes left: need 75% of 60 = 45 attended, so 19 of the 20; best 46 / 60', () => {
  assert.equal(mustAttend(40, 26, 20, 75), 19);
  const r = run({});
  assert.equal(r.items[3].value, '19 (you can miss 1)');
  assert.equal(r.items[4].value, '76.67%');
});
test('above the requirement: 36 of 40 can miss 8 (36 / 48 = 75%), not 9', () => {
  assert.equal(canMiss(40, 36, 75), 8);
  const r = run({ attended: '36', left: '' });
  assert.equal(r.items[1].value, 'At or above 75%');
  assert.equal(r.items[2].value, '8 classes and stay at 75% or more');
  assert.equal(r.items.length, 3);
});
test('impossible cases: 100% after a miss, and too few classes left', () => {
  assert.equal(toReach(10, 9, 100), Infinity);
  assert.match(run({ required: '100', left: '' }).items[2].value, /Not possible/);
  assert.match(run({ left: '5' }).items[3].value, /^Not enough classes left: even attending all 5 ends at 68\.89%/); // 31 / 45
});
test('no classes held yet: plan from the classes left only', () => {
  const r = run({ held: '0', attended: '0', left: '30' });
  assert.equal(r.items[0].value, 'No classes yet');
  assert.equal(r.items[1].value, '23 (you can miss 7)'); // 75% of 30 = 22.5, round up
});
test('refuses attended above held, fractions, zero or 101% requirement and text', () => {
  assert.throws(() => run({ attended: '41' }), /cannot be more than classes held/);
  assert.throws(() => run({ held: '40.5' }), /whole number/);
  assert.throws(() => run({ required: '0' }), /greater than 0/);
  assert.throws(() => run({ required: '101' }), /at most 100/);
  assert.throws(() => run({ left: 'ten' }), /valid number/);
  assert.throws(() => run({ held: '0', attended: '0', left: '' }), /No classes have been held/);
  assert.throws(() => run({ required: '75.555' }), /2 decimal places/);
});
