const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, solve } = require('./logic.js');
const run = o => spec.compute(Object.assign({ a: '3', b: '4', c: '', dp: '4' }, o));

test('3, 4 -> hypotenuse 5; angles 36.87° and 53.13°; area 6; height 12/5 = 2.4', () => {
  const r = run({});
  assert.equal(r.items[0].value, '5');
  assert.equal(r.items[1].value, '36.87°'); // atan(3/4)
  assert.equal(r.items[2].value, '53.13°');
  assert.equal(r.items[3].value, '6');
  assert.equal(r.items[4].value, '12');
  assert.equal(r.items[5].value, '2.4');
  assert.equal(r.items[6].value, 'Yes');
  assert.match(r.text, /c² = 3² \+ 4² = 9 \+ 16 = 25\nc = √25 = 5/);
});
test('missing leg: 5 and 13 -> 12; working shows 169 − 25 = 144', () => {
  const r = run({ a: '5', b: '', c: '13' });
  assert.equal(r.items[0].value, '12');
  assert.match(r.text, /b² = 13² − 5² = 169 − 25 = 144/);
  assert.equal(solve(null, 8, 17).a, 15);
});
test('1 and 1 -> √2 = 1.4142 (to 4 places), 45° each, not a triple', () => {
  const r = run({ a: '1', b: '1' });
  assert.equal(r.items[0].value, '1.4142');
  assert.equal(r.items[1].value, '45.00°');
  assert.equal(r.items[6].value, 'No');
  assert.equal(run({ a: '1', b: '1', dp: '0' }).items[0].value, '1');
});
test('all three sides: 6, 8, 10 is right; 6, 8, 11 is obtuse; 1, 2, 5 is no triangle', () => {
  assert.equal(run({ a: '6', b: '8', c: '10' }).items[0].value, 'Yes: a² + b² = c²');
  const o = run({ a: '6', b: '8', c: '11' });
  assert.equal(o.items[0].value, 'No: a² + b² ≠ c²');
  assert.equal(o.items[3].value, 'Obtuse at the angle opposite c');
  assert.equal(run({ a: '1', b: '2', c: '5' }).items[3].value, 'Not a triangle at all');
});
test('very large and very small legs stay accurate', () => {
  assert.equal(solve(3e11, 4e11, null).c, 5e11);
  // c − b = 5e-19, c + b ≈ 2e-6, so a = √(1e-24) = 1e-12 (a² − b² directly would lose most digits)
  assert.ok(Math.abs(solve(null, 1e-6, 1.0000000000005e-6).a - 1e-12) / 1e-12 < 1e-3);
});
test('triple check is exact: 1,000,000,000 and 1 is not a triple (√(10¹⁸ + 1) is not whole); 20, 21 -> 29 and 99, 4901 -> leg 4900 are', () => {
  assert.equal(run({ a: '1000000000', b: '1' }).items[6].value, 'No');
  assert.equal(run({ a: '20', b: '21' }).items[6].value, 'Yes'); // 400 + 441 = 841 = 29²
  assert.equal(run({ a: '99', b: '', c: '4901' }).items[6].value, 'Yes'); // 4901² − 99² = 4802 × 5000 = 4900²
  assert.equal(run({ a: '1.5', b: '2' }).items[6].value, 'No');
});
test('refuses a leg longer than the hypotenuse, one or no sides, zero and text', () => {
  assert.throws(() => run({ a: '13', b: '', c: '5' }), /must be longer/);
  assert.throws(() => run({ a: '5', b: '', c: '5' }), /must be longer/);
  assert.throws(() => run({ b: '' }), /exactly two sides/);
  assert.throws(() => run({ a: '0' }), /greater than 0/);
  assert.throws(() => run({ a: 'three' }), /valid number/);
  assert.throws(() => run({ dp: '11' }), /at most 10/);
});
