const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../../shared/lib.js');
const { generate, bits } = require('./logic.js');
const all = { lower: true, upper: true, digits: true, symbols: true };
test('length and every set included', () => {
  const rand = L.rng(42);
  for (let i = 0; i < 200; i++) {
    const p = generate(8, all, rand);
    assert.equal(p.length, 8);
    assert.match(p, /[a-z]/); assert.match(p, /[A-Z]/); assert.match(p, /[0-9]/); assert.match(p, /[^a-zA-Z0-9]/);
  }
});
test('no look-alikes', () => { const r = L.rng(7); for (let i = 0; i < 100; i++) assert.doesNotMatch(generate(40, { ...all, noSimilar: true }, r), /[0O1lI|]/); });
test('errors', () => { assert.throws(() => generate(8, {}, Math.random), /at least one/); assert.throws(() => generate(3, all, Math.random), /at least 4/); });
test('entropy', () => { assert.ok(Math.abs(bits(10, { digits: true }) - 10 * Math.log2(10)) < 1e-9); });
