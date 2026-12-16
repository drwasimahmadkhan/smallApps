const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const form = { amount: '1,000', from: 'hour', hours: '8', days: '6', weeks: '52' };
const vals = r => r.items.slice(0, 5).map(i => i.value);

test('defaults by hand: 1,000 an hour, 8 h x 6 days x 52 weeks = 2,496 h a year', () => {
  const r = app.spec.compute(form);
  // day 8,000; week 48,000; year 2,496,000; month 2,496,000 / 12 = 208,000.
  assert.deepEqual(vals(r), ['1,000.00', '8,000.00', '48,000.00', '208,000.00', '2,496,000.00']);
  assert.equal(r.items[5].value, '2,496');
  assert.equal(r.items[6].value, '208');
});

test('monthly to hourly: 100,000 a month at 40 h a week x 52 = 2,080 h a year is 576.92 an hour', () => {
  const r = app.spec.compute({ amount: '100000', from: 'month', hours: '8', days: '5', weeks: '52' });
  // yearly 1,200,000 / 2,080 = 576.923; day 4,615.38; week 23,076.92.
  assert.deepEqual(vals(r), ['576.92', '4,615.38', '23,076.92', '100,000.00', '1,200,000.00']);
});

test('yearly with unpaid weeks off and daily wage', () => {
  const r = app.convert(960000, 'year', 8, 5, 48); // 1,920 h
  assert.equal(r.hour, 500);
  assert.equal(r.month, 80000);
  const d = app.convert(2000, 'day', 8, 6, 52);
  assert.equal(d.hour, 250);
  assert.equal(d.year, 624000); // 2,000 x 6 x 52
});

test('zero pay gives zero everywhere', () => {
  assert.deepEqual(vals(app.spec.compute({ ...form, amount: '0' })), Array(5).fill('0.00'));
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => app.spec.compute({ ...form, amount: 'abc' }), /valid number for Pay/);
  assert.throws(() => app.spec.compute({ ...form, amount: '-5' }), /at least 0/);
  assert.throws(() => app.spec.compute({ ...form, hours: '25' }), /at most 24/);
  assert.throws(() => app.spec.compute({ ...form, days: '0' }), /greater than 0/);
  assert.throws(() => app.spec.compute({ ...form, weeks: '60' }), /at most 52.18/);
  assert.throws(() => app.spec.compute({ ...form, from: 'fortnight' }), /what the pay is per/);
});
