const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, parse, countSig } = require('./logic.js');
const run = (number, sig, mode) => spec.compute({ number, sig: String(sig), mode: mode || 'up' });

test('rounding by hand: 0.004567 -> 0.0046, 123456 -> 123000, 1.5 -> 1.500', () => {
  const r = run('0.004567', 2);
  assert.equal(r.items[0].value, '0.0046');
  assert.equal(r.items[1].value, '4.6 × 10^-3');
  assert.equal(r.items[2].value, '4.6e-3');
  const b = run('123456', 3);
  assert.equal(b.items[0].value, '123000');
  assert.equal(b.items[1].value, '1.23 × 10^5');
  assert.match(b.note, /cannot tell how many are significant/);
  assert.equal(run('1.5', 4).items[0].value, '1.500');
});

test('exact decimal rounding: 2.675 -> 2.68 (a float would give 2.67), carries 9.996 -> 10.0', () => {
  assert.equal(run('2.675', 3).items[0].value, '2.68');
  assert.equal(run('9.996', 3).items[0].value, '10.0');
  assert.equal(run('999.7', 3).items[1].value, '1.00 × 10^3');
  assert.equal(run('6.02214076e23', 4).items[1].value, '6.022 × 10^23');
});

test('half to even versus half up: 2.665 and -45.65', () => {
  assert.equal(run('2.665', 3, 'up').items[0].value, '2.67');
  assert.equal(run('2.665', 3, 'even').items[0].value, '2.66');
  assert.equal(run('-45.65', 3, 'up').items[0].value, '-45.7');
  assert.equal(run('-45.65', 3, 'even').items[0].value, '-45.6');
  assert.equal(run('2.6651', 3, 'even').items[0].value, '2.67'); // more than half goes up
});

test('counting significant figures as written', () => {
  const c = s => { const x = countSig(parse(s)); return x.min === x.max ? x.min : `${x.min}-${x.max}`; };
  assert.equal(c('0.00450'), 3);
  assert.equal(c('1200'), '2-4');
  assert.equal(c('1200.'), 4);
  assert.equal(c('1.20e3'), 3);
  assert.equal(c('100.0'), 4);
  assert.equal(c('1,234'), 4);
  assert.equal(run('0.000', 2).items[2].value, 'Not defined for zero');
  assert.equal(run('1.2 x 10^5', 1).items[0].value, '100000');
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => run('abc', 2), /is not a number/);
  assert.throws(() => run('0x1A', 2), /is not a number/);
  assert.throws(() => run('1,23', 2), /commas in the wrong places/);
  assert.throws(() => run('', 2), /Enter a number/);
  assert.throws(() => run('12', 0), /at least 1/);
  assert.throws(() => run('12', '2.5'), /whole number from 1 to 20/);
  assert.throws(() => run('1e999', 2), /between -300 and 300/);
  assert.throws(() => spec.compute({ number: '1', sig: '2', mode: 'down' }), /rounding rule/);
});
