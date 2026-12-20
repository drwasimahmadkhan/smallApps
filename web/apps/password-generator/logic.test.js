const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../../shared/lib.js');
const { generate, bits, crackTime, pools, spec, pickIndex } = require('./logic.js');
const all = { lower: true, upper: true, digits: true, symbols: true };

test('length and every set included', () => {
  const rand = L.rng(42);
  for (let i = 0; i < 200; i++) {
    const p = generate(8, all, rand);
    assert.equal(p.length, 8);
    assert.match(p, /[a-z]/); assert.match(p, /[A-Z]/); assert.match(p, /[0-9]/); assert.match(p, /[^a-zA-Z0-9]/);
  }
});
test('no look-alikes, and excluded characters never appear', () => {
  const r = L.rng(7);
  for (let i = 0; i < 100; i++) assert.doesNotMatch(generate(40, { ...all, noSimilar: true }, r), /[0O1lI|]/);
  for (let i = 0; i < 100; i++) assert.doesNotMatch(generate(40, { ...all, exclude: '{}[]()' }, r), /[{}[\]()]/);
});
test('pool sizes and entropy by hand: 26+26+10+24 = 86; without look-alikes 25+24+8+24 = 81', () => {
  assert.equal(pools(all).join('').length, 86);
  assert.equal(pools({ ...all, noSimilar: true }).join('').length, 81);
  assert.ok(Math.abs(bits(10, { digits: true }) - 10 * Math.log2(10)) < 1e-9);
  assert.ok(Math.abs(bits(16, { ...all, noSimilar: true }) - 16 * Math.log2(81)) < 1e-9); // 101.4 bits
});
test('guess time at 1e10 tries a second: 2^39 / 1e10 = 55 s; 2^49 / 1e10 = 16 hours', () => {
  assert.equal(crackTime(40), '55 seconds');
  assert.equal(crackTime(50), '16 hours');
  assert.equal(crackTime(20), 'Under a second');
  assert.equal(crackTime(104), 'More than 10^13 years');
});
test('compute gives the requested number of passwords', () => {
  const r = spec.compute({ length: '20', count: '3', ...all, noSimilar: true, exclude: '' });
  const list = r.text.split('\n');
  assert.equal(list.length, 3);
  assert.ok(list.every(p => p.length === 20));
  assert.equal(r.items[0].value, 'Very strong (127 bits)');
});
test('errors', () => {
  assert.throws(() => generate(8, {}, Math.random), /at least one/);
  assert.throws(() => generate(3, all, Math.random), /at least 4/);
  assert.throws(() => generate(8, { digits: true, exclude: '0123456789' }, Math.random), /numbers is excluded/);
  assert.throws(() => spec.compute({ length: '3', count: '1', ...all }), /at least 4/);
  assert.throws(() => spec.compute({ length: '12', count: 'many', ...all }), /valid number/);
});
test('re-audit: characters are picked without bias, every digit within 5% of its fair share', () => {
  const rand = L.rng(5);
  const counts = {};
  for (let i = 0; i < 400; i++) for (const c of generate(100, { digits: true }, rand)) counts[c] = (counts[c] || 0) + 1;
  assert.equal(Object.keys(counts).length, 10);
  for (const d of '0123456789') assert.ok(Math.abs(counts[d] - 4000) < 200, d + ': ' + counts[d]);
  // the top of the random range is redrawn instead of wrapping onto the first characters
  let calls = 0; const edge = () => (calls++ === 0 ? 0.9999999999 : 0.5);
  assert.equal(pickIndex(3, edge), 2); // redrawn 0.5 -> 2^31, and 2^31 mod 3 = 2 (2 = -1 mod 3, odd power)
  assert.equal(calls, 2);
});
