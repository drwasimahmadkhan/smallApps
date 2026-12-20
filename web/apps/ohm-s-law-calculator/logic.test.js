const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, parseValue, solve, si } = require('./logic.js');
const run = o => spec.compute(Object.assign({ v: '', i: '', r: '', p: '' }, o));

test('12 V across 4.7 kΩ: I = 12/4,700 = 2.553 mA, P = 144/4,700 = 30.64 mW, a 1/8 W resistor is enough', () => {
  const r = run({ v: '12', r: '4.7k' });
  assert.equal(r.items[1].value, '2.553 mA');
  assert.equal(r.items[3].value, '30.64 mW');
  assert.equal(r.items[4].value, 'I = V ÷ R, P = V² ÷ R');
  assert.equal(r.items[5].value, '0.125 W (1/8 W)');
});

test('a 1,000 W heater on 230 V: I = 4.348 A, R = 230²/1,000 = 52.9 Ω', () => {
  const r = run({ v: '230', p: '1000' });
  assert.equal(r.items[1].value, '4.348 A');
  assert.equal(r.items[2].value, '52.9 Ω');
});

test('every pair gives the same circuit (10 V, 2 A, 5 Ω, 20 W)', () => {
  const want = { v: 10, i: 2, r: 5, p: 20 };
  const pairs = [['v', 'i'], ['v', 'r'], ['v', 'p'], ['i', 'r'], ['i', 'p'], ['r', 'p']];
  for (const [a, b] of pairs) {
    const g = { v: null, i: null, r: null, p: null }; g[a] = want[a]; g[b] = want[b];
    const s = solve(g);
    for (const k of ['v', 'i', 'r', 'p']) assert.ok(Math.abs(s[k] - want[k]) < 1e-9, `${a}+${b} -> ${k}`);
  }
});

test('reads prefixes and resistor codes: 20mA, 4k7, 2M2, 100R, 500 mW, 1e3', () => {
  assert.ok(Math.abs(parseValue('20mA', 'i') - 0.02) < 1e-15);
  assert.ok(Math.abs(parseValue('4k7', 'r') - 4700) < 1e-9);
  assert.ok(Math.abs(parseValue('2M2', 'r') - 2.2e6) < 1e-6);
  assert.equal(parseValue('100R', 'r'), 100);
  assert.equal(parseValue('500 mW', 'p'), 0.5);
  assert.equal(parseValue('1e3', 'v'), 1000);
  assert.equal(si(0.0005, 'A'), '500 µA');
});

test('refuses one, three or four values, zero, negatives, words and junk prefixes', () => {
  assert.throws(() => run({ v: '12' }), /exactly two .*you filled in 1/);
  assert.throws(() => run({ v: '12', i: '1', r: '12' }), /exactly two/);
  assert.throws(() => run({ v: '0', r: '10' }), /greater than 0/);
  assert.throws(() => run({ v: '-5', r: '10' }), /greater than 0/);
  assert.throws(() => run({ v: 'twelve', r: '10' }), /valid number for Voltage/);
  assert.throws(() => run({ v: '12', r: '10x' }), /valid number for Resistance/);
  assert.throws(() => run({ v: '12', r: '1e20' }), /between 1 pico and 1 tera/);
});
