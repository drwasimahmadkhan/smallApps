const test = require('node:test');
const assert = require('node:assert/strict');
const { target, spec } = require('./logic.js');
const form = { kg: '70', ex: '30', hot: false, glass: '250', hours: '16' };

test('70 kg: 2.31 l base + 0.35 l for 30 min exercise = 2.66 l', () => { assert.ok(Math.abs(target(70, 30, false) - 2.66) < 1e-9); });
test('hot weather adds half a litre', () => { assert.ok(Math.abs(target(70, 0, true) - 2.81) < 1e-9); assert.ok(Math.abs(target(70, 30, true) - 3.16) < 1e-9); });
test('defaults: 2.7 l = 11 glasses of 250 ml (10.64 rounded up), one every 87 minutes', () => {
  const r = spec.compute(form);
  assert.equal(r.items[0].value, '2.7 litres');
  assert.equal(r.items[1].value, '11 × 250 ml');
  assert.equal(r.items[2].value, '87 minutes'); // 960 / 11
  assert.equal(r.items[4].value, '0.35 litres');
});
test('blank exercise counts as none', () => { assert.equal(spec.compute({ ...form, ex: '' }).items[0].value, '2.3 litres'); });
test('rejects bad input', () => {
  assert.throws(() => spec.compute({ ...form, kg: '5' }), /at least 20/);
  assert.throws(() => spec.compute({ ...form, ex: 'lots' }), /valid number/);
  assert.throws(() => spec.compute({ ...form, ex: '700' }), /600 minutes/);
  assert.throws(() => spec.compute({ ...form, glass: '0' }), /at least 50/);
});
