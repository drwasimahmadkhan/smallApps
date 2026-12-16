const test = require('node:test');
const assert = require('node:assert/strict');
const { roi, spec } = require('./logic.js');
const form = { invested: '2,000,000', returned: '2,600,000', income: '180,000', costs: '90,000', from: '', to: '' };

test('roi with income and costs: gain 20 on 110 put in', () => { const r = roi(100, 120, 10, 10); assert.equal(r.gain, 20); assert.ok(Math.abs(r.roi - 20 / 110) < 1e-12); });
test('defaults by hand: 2,600,000 + 180,000 - 2,090,000 = 690,000 profit, ROI 33.01%', () => {
  const r = spec.compute(form);
  assert.equal(r.items[0].value, '33.01%'); assert.equal(r.items[1].value, '690,000.00'); assert.equal(r.items[2].value, '2,090,000.00');
});
test('annualized: 21% over 730 days is about 10.01% a year', () => {
  const r = spec.compute({ invested: '100', returned: '121', income: '', costs: '', from: '2021-01-01', to: '2023-01-01' });
  assert.equal(r.items[3].value, '10.01%'); assert.equal(r.items[4].value, '2.00 years');
});
test('total loss has no annualized rate', () => {
  const r = spec.compute({ invested: '100', returned: '0', income: '', costs: '', from: '2020-01-01', to: '2021-01-01' });
  assert.equal(r.items[1].label, 'Loss'); assert.equal(r.items.length, 4);
});
test('rejects bad dates, one date only and negative income', () => {
  assert.throws(() => spec.compute({ ...form, from: '2022-01-01', to: '2021-01-01' }), /after the purchase/);
  assert.throws(() => spec.compute({ ...form, from: '2022-01-01' }), /both dates/);
  assert.throws(() => spec.compute({ ...form, income: '-5' }), /at least 0/);
  assert.throws(() => spec.compute({ ...form, invested: '0' }), /greater than 0/);
});
