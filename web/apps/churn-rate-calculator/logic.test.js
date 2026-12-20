const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, churn } = require('./logic.js');
const form = { start: '1,000', added: '150', end: '1,050', months: '1' };

test('one month by hand: 1,000 + 150 - 1,050 = 100 lost, churn 10%, retention (1,050 - 150) / 1,000 = 90%', () => {
  const r = spec.compute(form);
  assert.equal(r.items[0].value, '10.00%');
  assert.equal(r.items[1].value, '90.00%');
  assert.equal(r.items[2].value, '100');
  assert.equal(r.items[3].value, '+50 (+5.00%)');
  // yearly: 1 - 0.9^12 = 1 - 0.282430 = 71.76%
  assert.equal(r.items[4].value, '71.76%');
  assert.equal(r.items[5].value, '10.0 months');
});

test('quarter: 270 lost of 1,000 = 27%; monthly = 1 - 0.73^(1/3) = 9.96% (0.90041^3 = 0.73)', () => {
  const r = spec.compute({ start: '1000', added: '300', end: '1030', months: '3' });
  assert.equal(r.items[0].label, 'Churn over 3 months');
  assert.equal(r.items[0].value, '27.00%');
  assert.equal(r.items[4].value, '9.96%');
  assert.equal(Math.round(Math.pow(1 - churn(1000, 300, 1030, 3).monthly, 3) * 1e6) / 1e6, 0.73);
});

test('projection: month 1 = 1,050 x 0.9 + 150 = 1,095; levels off at 150 / 0.10 = 1,500', () => {
  const r = spec.compute(form);
  assert.deepEqual(r.table.rows[0], ['Month 1', '1,095']);
  assert.deepEqual(r.table.rows[1], ['Month 2', '1,136']); // 1,095 x 0.9 + 150 = 1,135.5
  assert.match(r.note, /near 1,500/);
});

test('no churn and losing everyone are both handled', () => {
  const none = spec.compute({ start: '200', added: '0', end: '200', months: '1' });
  assert.equal(none.items[0].value, '0.00%');
  assert.equal(none.items[5].value, 'no churn: no limit');
  const all = spec.compute({ start: '200', added: '0', end: '0', months: '12' });
  assert.equal(all.items[0].value, '100.00%');
  assert.equal(all.items[3].value, '−200 (−100.00%)');
});

test('refuses impossible and bad counts with friendly messages', () => {
  assert.throws(() => spec.compute({ ...form, end: '2,000' }), /cannot be more than start \+ new/);
  assert.throws(() => spec.compute({ start: '100', added: '500', end: '0', months: '1' }), /new customers left too.*shorter period/);
  assert.throws(() => spec.compute({ ...form, start: '0' }), /at least 1/);
  assert.throws(() => spec.compute({ ...form, added: '1.5' }), /whole number/);
  assert.throws(() => spec.compute({ ...form, start: 'many' }), /valid number/);
  assert.throws(() => spec.compute({ ...form, months: '2' }), /period length/);
});
