const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const near = (a, b, tol = 0.01) => assert.ok(Math.abs(a - b) < tol, `${a} != ${b}`);

test('10% for 1 year: 100 becomes 110, 100 buys 90.91', () => {
  const r = app.impact(100, 10, 1);
  near(r.futureCost, 110, 1e-9);
  near(r.buyingPower, 90.91);
});
test('doubling at ~7.2% over 10 years', () => { near(app.impact(1, 7.177, 10).futureCost, 2); });
test('defaults: 100,000 at 10% for 10 years (1.1^10 = 2.59374)', () => {
  const r = app.spec.compute({ amount: '100,000', rate: '10', years: '10' });
  assert.equal(r.items[0].value, '259,374.25');
  assert.equal(r.items[1].value, '38,554.33');
  assert.equal(r.items[2].value, '61.4%');
  assert.equal(r.items[3].value, '7.3 years');
  assert.equal(r.table.rows.length, 10);
});
test('deflation is shown as buying power gained, zero inflation never doubles', () => {
  const r = app.spec.compute({ amount: '100', rate: '-10', years: '1' });
  assert.equal(r.items[2].label, 'Buying power gained (deflation)');
  assert.equal(r.items[2].value, '11.1%');
  assert.equal(r.items[3].value, 'never (prices fall each year)');
  assert.equal(r.items[0].value, '90.00');
  assert.equal(r.items[1].value, '111.11'); // 100 / 0.9
  assert.equal(app.spec.compute({ amount: '100', rate: '0', years: '5' }).items[3].value, 'never (no inflation)');
});
test('rejects zero, bad and out-of-range input', () => {
  assert.throws(() => app.spec.compute({ amount: '0', rate: '5', years: '1' }), /Amount/);
  assert.throws(() => app.spec.compute({ amount: '100', rate: 'abc', years: '1' }), /valid number/);
  assert.throws(() => app.spec.compute({ amount: '100', rate: '5', years: '1.5' }), /whole number/);
  assert.throws(() => app.spec.compute({ amount: '1e20', rate: '5', years: '1' }), /too large/);
});
test('Pakistan-style 25% for 3 years by hand: 1.25^3 = 1.953125', () => {
  const r = app.spec.compute({ amount: '50,000', rate: '25', years: '3' });
  assert.equal(r.items[0].value, '97,656.25');
  assert.equal(r.items[1].value, '25,600.00'); // 50,000 / 1.953125
  assert.equal(r.items[2].value, '48.8%');
  assert.deepEqual(r.table.rows[0], [1, '62,500.00', '40,000.00']);
});
