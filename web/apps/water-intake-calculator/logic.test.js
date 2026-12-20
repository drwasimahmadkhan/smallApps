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
test('per-hour figure and the over 1 litre an hour warning', () => {
  // Defaults: 2.66 l / 16 h = 166 ml an hour, no warning.
  const r = spec.compute(form);
  assert.equal(r.items[5].value, '166 ml');
  assert.ok(!r.items.some(i => i.label === 'Warning'));
  // 120 kg, 300 min, hot: 3.96 + 3.5 + 0.5 = 7.96 l over 6 h = 1.33 l an hour.
  const w = spec.compute({ kg: '120', ex: '300', hot: true, glass: '500', hours: '6' });
  assert.equal(w.items[0].label, 'Warning');
  assert.match(w.items[0].value, /1\.33 l/);
  assert.equal(w.items[1].value, '8.0 litres');
});
test('hex and binary forms are refused as typos', () => {
  assert.throws(() => spec.compute({ ...form, kg: '0x46' }), /valid number for Weight/);
  assert.throws(() => spec.compute({ ...form, hours: '0b10000' }), /valid number for Waking hours/);
  assert.throws(() => spec.compute({ ...form, kg: '' }), /valid number for Weight/);
});
