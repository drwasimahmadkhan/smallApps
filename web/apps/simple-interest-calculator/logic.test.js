const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../../shared/lib.js');
const app = require('./logic.js');
const form = { principal: '100,000', rate: '12', time: '3', unit: 'years', basis: '365' };

test('defaults by hand: 100,000 at 12% for 3 years = 36,000 interest, 136,000 total, 3,777.78 a month', () => {
  const r = app.spec.compute(form);
  assert.equal(r.items[0].value, '36,000.00');
  assert.equal(r.items[1].value, '136,000.00');
  assert.equal(r.items[3].value, '12,000.00');
  assert.equal(r.items[4].label, 'Equal monthly instalment (36 months)');
  assert.equal(r.items[4].value, '3,777.78'); // 136,000 / 36
  assert.deepEqual(r.table.rows[2], ['Year 3', '12,000.00', '36,000.00', '136,000.00']);
});

test('days: 50,000 at 10% for 73 days is 1,000 on a 365-day year and 1,013.89 on 360', () => {
  const a = app.spec.compute({ principal: '50000', rate: '10', time: '73', unit: 'days', basis: '365' });
  assert.equal(a.items[0].value, '1,000.00'); // 50,000 x 0.10 x 73/365 = 50,000 x 0.10 x 0.2
  const b = app.spec.compute({ principal: '50000', rate: '10', time: '73', unit: 'days', basis: '360' });
  assert.equal(b.items[0].value, '1,013.89'); // 5,000 x 73/360
  assert.equal(a.items.length, 4, 'no monthly instalment for a period in days');
});

test('months and a part year: 60,000 at 10% for 18 months = 9,000; table splits 6,000 + 3,000', () => {
  const r = app.spec.compute({ principal: '60000', rate: '10', time: '18', unit: 'months', basis: '365' });
  assert.equal(r.items[0].value, '9,000.00');
  assert.equal(r.items[2].value, '1.5');
  assert.deepEqual(r.table.rows.map(x => x[1]), ['6,000.00', '3,000.00']);
  assert.equal(r.table.rows[1][0], 'Year 2 (part)');
});

test('flat rate shown as its reducing-balance equivalent: that rate gives the same EMI', () => {
  const apr = app.flatToReducing(100000, 136000 / 36, 36);
  // An EMI at the found rate must reproduce the flat instalment of 3,777.78.
  assert.ok(Math.abs(L.pmt(apr / 1200, 36, 100000) - 136000 / 36) < 1e-6);
  // A flat rate always costs more than the same reducing rate, and less than double it.
  assert.ok(apr > 12 && apr < 24);
  assert.equal(app.flatToReducing(1200, 100, 12), 0, 'no interest means 0%');
});

test('zero rate gives no interest and no misleading equivalent rate', () => {
  const r = app.spec.compute({ ...form, rate: '0' });
  assert.equal(r.items[0].value, '0.00');
  assert.equal(r.items.length, 5);
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => app.spec.compute({ ...form, principal: 'abc' }), /valid number for Principal/);
  assert.throws(() => app.spec.compute({ ...form, principal: '0x10' }), /valid number/);
  assert.throws(() => app.spec.compute({ ...form, principal: '-5' }), /greater than 0/);
  assert.throws(() => app.spec.compute({ ...form, rate: '150' }), /at most 100/);
  assert.throws(() => app.spec.compute({ ...form, time: '0' }), /greater than 0/);
  assert.throws(() => app.spec.compute({ ...form, time: '500' }), /at most 100/);
  assert.throws(() => app.spec.compute({ ...form, unit: 'weeks' }), /years, months or days/);
});
