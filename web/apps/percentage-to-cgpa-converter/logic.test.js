const test = require('node:test');
const assert = require('node:assert/strict');
const { spec } = require('./logic.js');
const run = o => spec.compute(Object.assign({ direction: 'c2p', value: '3.2', scale: '4', method: 'linear', a: '7.1', b: '11' }, o));

test('proportional: 3.2 / 4 = 80%, and 75% on a 4-point scale = 3.00', () => {
  assert.equal(run({}).items[0].value, '80.00%');
  assert.equal(run({ direction: 'p2c', value: '75' }).items[0].value, '3.00 / 4');
  assert.equal(run({ direction: 'p2c', value: '75%', scale: '5' }).items[0].value, '3.75 / 5');
  assert.deepEqual(run({}).table.rows[7], ['3.5', '87.50%']);
});

test('CBSE: 8.6 x 9.5 = 81.7%, and 76% / 9.5 = 8.00', () => {
  assert.equal(run({ method: 'cbse', scale: '10', value: '8.6' }).items[0].value, '81.70%');
  assert.equal(run({ method: 'cbse', scale: '10', value: '76', direction: 'p2c' }).items[0].value, '8.00 / 10');
  assert.equal(run({ method: 'cbse', scale: '10' }).items[2].value, '% = CGPA × 9.5 (CBSE)');
});

test('custom formula 7.1 x CGPA + 11: CGPA 8 = 67.8% and back', () => {
  assert.equal(run({ method: 'custom', scale: '10', value: '8' }).items[0].value, '67.80%');
  assert.equal(run({ method: 'custom', scale: '10', value: '67.8', direction: 'p2c' }).items[0].value, '8.00 / 10');
  assert.equal(run({ method: 'custom', scale: '10', value: '8' }).items[3].value, 'CGPA 0 = 11.00%, CGPA 10 = 82.00%');
});

test('values a formula cannot reach are explained, not guessed', () => {
  // CBSE tops out at 10 x 9.5 = 95%
  assert.throws(() => run({ method: 'cbse', scale: '10', value: '97', direction: 'p2c' }), /above the 10-point maximum.*95\.00%/);
  // 7.1 x CGPA + 11 starts at 11%
  assert.throws(() => run({ method: 'custom', scale: '10', value: '5', direction: 'p2c' }), /below a CGPA of 0.*11\.00%/);
  assert.throws(() => run({ method: 'custom', scale: '10', a: '12', b: '0', value: '9' }), /outside 0 to 100%/);
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => run({ value: '4.5' }), /at most 4/);
  assert.throws(() => run({ direction: 'p2c', value: '120' }), /at most 100/);
  assert.throws(() => run({ value: 'abc' }), /valid number for CGPA/);
  assert.throws(() => run({ value: '0x3' }), /valid number/);
  assert.throws(() => run({ method: 'cbse', scale: '4' }), /10-point scale/);
  assert.throws(() => run({ method: 'custom', a: '0' }), /greater than 0/);
  assert.throws(() => run({ method: 'toString' }), /Choose a conversion method/);
  assert.throws(() => run({ value: '' }), /Enter a number/);
});
