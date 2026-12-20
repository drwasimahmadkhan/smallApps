const test = require('node:test');
const assert = require('node:assert/strict');
const { calc, spec } = require('./logic.js');

test('X% of Y and X is what % of Y', () => {
  assert.equal(calc('of', 15, 200), 30);
  assert.equal(calc('what', 30, 200), 15);
});
test('percentage change uses the size of the starting value', () => {
  assert.equal(calc('change', 80, 100), 25);
  assert.equal(calc('change', 100, 80), -20);
  assert.equal(calc('change', -50, -25), 50);
});
test('add, subtract and reverse a percentage (117 incl. 17% tax was 100)', () => {
  assert.ok(Math.abs(calc('add', 100, 17) - 117) < 1e-9);
  assert.equal(calc('sub', 200, 25), 150);
  assert.ok(Math.abs(calc('reverse', 117, 17) - 100) < 1e-9);
});
test('defaults: 15% of 2,400 = 360, 2,040 remaining', () => {
  const r = spec.compute({ mode: 'of', a: '15', b: '2,400' });
  assert.equal(r.items[0].value, '360'); assert.equal(r.items[1].value, '2,040');
  assert.equal(spec.compute({ mode: 'change', a: '80', b: '60' }).items[1].label, 'Decrease');
});
test('division by zero and bad input', () => {
  assert.throws(() => calc('what', 1, 0), /cannot be zero/);
  assert.throws(() => calc('change', 0, 5), /cannot be zero/);
  assert.throws(() => calc('reverse', 5, -100), /above -100/);
  assert.throws(() => spec.compute({ mode: 'of', a: 'ten', b: '5' }), /valid number/);
  assert.throws(() => spec.compute({ mode: 'of', a: '1e300', b: '1e300' }), /at most 1000000000000000/);
  assert.throws(() => spec.compute({ mode: 'toString', a: '1', b: '2' }), /Choose a valid calculation/);
  assert.throws(() => calc('constructor', 1, 2), /Choose a valid calculation/);
});
test('re-audit by hand: Rs 2,400 + 18% GST = 2,832; 2,832 incl. 18% was 2,400; a 10% discount reversed', () => {
  const add = spec.compute({ mode: 'add', a: '2,400', b: '18' });
  assert.equal(add.items[0].value, '2,832');
  assert.equal(add.items[1].value, '432');
  const rev = spec.compute({ mode: 'reverse', a: '2832', b: '18' });
  assert.equal(rev.items[0].value, '2,400');
  assert.equal(rev.items[1].value, '432');
  // 900 after a 10% cut was 1,000: 900 / (1 - 0.10)
  const cut = spec.compute({ mode: 'reverse', a: '900', b: '-10' });
  assert.equal(cut.items[0].label, 'Original value before −10%');
  assert.equal(cut.items[0].value, '1,000');
});
test('re-audit: no change, a fall to zero and a percentage of a negative value', () => {
  const same = spec.compute({ mode: 'change', a: '50', b: '50' });
  assert.equal(same.items[0].value, '0%');
  assert.equal(same.items[1].label, 'No change');
  assert.equal(spec.compute({ mode: 'change', a: '80', b: '0' }).items[0].value, '-100%');
  assert.equal(spec.compute({ mode: 'what', a: '45', b: '-180' }).items[0].value, '-25%');
});
