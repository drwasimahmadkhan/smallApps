const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');

test('adding 18% to 1,000 gives 1,180 with 180 tax', () => {
  const r = app.addTax(1000, 18);
  assert.equal(r.gross, 1180); assert.equal(r.tax, 180);
});
test('removing 18% from 1,180 gives 1,000 (not 1,180 x 0.82)', () => {
  const r = app.removeTax(1180, 18);
  assert.ok(Math.abs(r.net - 1000) < 1e-9); assert.ok(Math.abs(r.tax - 180) < 1e-9);
});
test('compute in both directions: 17% on 2,500 and out of 2,925', () => {
  const add = app.spec.compute({ amount: '2,500', rate: '17', mode: 'net' });
  assert.equal(add.items[0].value, '2,925.00'); assert.equal(add.items[1].value, '425.00');
  const rem = app.spec.compute({ amount: '2,925', rate: '17', mode: 'gross' });
  assert.equal(rem.items[0].value, '2,500.00'); assert.equal(rem.items[1].value, '425.00');
});
test('zero rate and zero amount are fine', () => {
  assert.equal(app.spec.compute({ amount: '0', rate: '18', mode: 'net' }).items[0].value, '0.00');
  assert.equal(app.spec.compute({ amount: '99', rate: '0', mode: 'gross' }).items[1].value, '0.00');
});
test('rejects negative and non-numeric input', () => {
  assert.throws(() => app.spec.compute({ amount: '-1', rate: '18', mode: 'net' }), /at least 0/);
  assert.throws(() => app.spec.compute({ amount: '100', rate: 'gst', mode: 'net' }), /valid number/);
});
test('re-audit: paisa rounding keeps net + tax equal to the total', () => {
  // 18% of Rs 0.25 is 0.045, rounded to 0.05, so the total is 0.30
  assert.deepEqual(app.invoice(0.25, 18, 'net'), { net: 0.25, tax: 0.05, gross: 0.30 });
  // 100 including 18%: 100 / 1.18 = 84.7458 -> 84.75 before tax, so the tax is 15.25
  const r = app.spec.compute({ amount: '100', rate: '18', mode: 'gross' });
  assert.equal(r.items[0].value, '84.75'); assert.equal(r.items[1].value, '15.25');
  // 18% inside an inclusive price is 18 / 118 = 15.25% of it
  assert.equal(r.items[4].value, '15.25%');
});
test('re-audit: other-rates table includes your rate and the mode is checked', () => {
  const r = app.spec.compute({ amount: '1,000', rate: '17.5', mode: 'net' });
  assert.equal(r.table.rows.length, 8);
  assert.deepEqual(r.table.rows[5], ['17.50% (yours)', '175.00', '1,000.00', '1,175.00']);
  assert.deepEqual(r.table.rows[0], ['5%', '50.00', '1,000.00', '1,050.00']);
  assert.equal(app.spec.compute({ amount: '1,000', rate: '18', mode: 'net' }).table.rows.length, 7);
  assert.throws(() => app.spec.compute({ amount: '100', rate: '18', mode: 'both' }), /Choose a valid/);
  assert.throws(() => app.spec.compute({ amount: '1e13', rate: '18', mode: 'net' }), /at most/);
});
