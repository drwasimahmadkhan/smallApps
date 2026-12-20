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
  assert.equal(r.items[1].label, 'Loss'); assert.equal(r.items.length, 5);
  assert.equal(r.items[3].value, 'not meaningful: the whole amount was lost');
});
test('rejects bad dates, one date only and negative income', () => {
  assert.throws(() => spec.compute({ ...form, from: '2022-01-01', to: '2021-01-01' }), /after the purchase/);
  assert.throws(() => spec.compute({ ...form, from: '2022-01-01' }), /both dates/);
  assert.throws(() => spec.compute({ ...form, income: '-5' }), /at least 0/);
  assert.throws(() => spec.compute({ ...form, invested: '0' }), /greater than 0/);
});
test('re-audit: short periods do not blow up; under a year carries a note', () => {
  // 10% in one day: 1.1^365.24 - 1 is about 1.3 × 10^15, far past any sensible yearly figure
  const day = spec.compute({ invested: '100', returned: '110', income: '', costs: '', from: '2027-01-01', to: '2027-01-02' });
  assert.equal(day.items[3].value, 'over 10,000%: the period is too short to turn into a yearly rate');
  assert.equal(day.items[4].value, '1 day');
  // 5% over 182 days: 182 / 365.2425 = 0.4983 years; 1.05^(1/0.4983) - 1 = 10.29%
  const half = spec.compute({ invested: '1,000', returned: '1,050', income: '', costs: '', from: '2027-01-01', to: '2027-07-02' });
  assert.equal(half.items[3].value, '10.29%'); assert.equal(half.items[4].value, '182 days');
  assert.match(half.note, /less than a year/);
  assert.equal(spec.compute(form).note, undefined);
});
