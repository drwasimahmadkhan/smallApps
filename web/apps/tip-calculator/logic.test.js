const test = require('node:test');
const assert = require('node:assert/strict');
const { tip, spec } = require('./logic.js');
const form = { bill: '4,850', pct: '10', tax: '0', tipOn: 'before', people: '3', round: '10' };

test('basic split: 1,000 + 10% between 4 = 275 each', () => { const r = tip(1000, 10, 4, 0); assert.equal(r.total, 1100); assert.equal(r.each, 275); });
test('rounding up to 10: 1,100 / 3 = 366.67 -> 370, 10 extra', () => { const r = tip(1000, 10, 3, 10); assert.equal(r.each, 370); assert.ok(Math.abs(r.extra - 10) < 1e-9); });
test('exact amount not rounded further', () => { assert.equal(tip(300, 0, 3, 100).each, 100); });
test('defaults by hand: 4,850 + 485 tip = 5,335 / 3 = 1,778.33 -> 1,780', () => {
  const r = spec.compute(form);
  assert.equal(r.items[0].value, '1,780.00'); assert.equal(r.items[1].value, '485.00'); assert.equal(r.items[2].value, '5,335.00');
});
test('tip after 16% tax: tax 776, tip 562.60, total 6,188.60', () => {
  const r = spec.compute({ ...form, tax: '16', tipOn: 'after', round: '0' });
  assert.equal(r.items[1].value, '562.60'); assert.equal(r.items[2].value, '776.00'); assert.equal(r.items[3].value, '6,188.60');
  assert.equal(r.items[0].value, '2,062.87');
});
test('rejects zero people, negative tip and bad tax', () => {
  assert.throws(() => spec.compute({ ...form, people: '0' }), /People/);
  assert.throws(() => spec.compute({ ...form, pct: '-5' }), /at least 0/);
  assert.throws(() => spec.compute({ ...form, tax: 'abc' }), /valid number/);
});
