const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const form = { salary: '100,000', period: 'month', mode: 'percent', value: '15', inflation: '10' };

test('defaults by hand: 15% on 100,000 = 115,000 a month, 1,380,000 a year; real raise 1.15 / 1.10 - 1 = 4.55%', () => {
  const r = app.spec.compute(form);
  assert.equal(r.items[0].value, '115,000.00');
  assert.equal(r.items[1].value, '1,380,000.00');
  assert.equal(r.items[2].value, '15,000.00');
  assert.equal(r.items[3].value, '180,000.00');
  assert.equal(r.items[5].value, '4.55%');
  assert.equal(r.items[6].value, '110,000.00');
});

test('fixed amount and new-salary modes give the percentage', () => {
  assert.equal(app.spec.compute({ ...form, mode: 'amount', value: '12,000', inflation: '' }).items[4].value, '12.00%');
  const r = app.spec.compute({ ...form, mode: 'new', value: '125000', inflation: '' });
  assert.equal(r.items[4].value, '25.00%');
  assert.equal(r.items.length, 5, 'no inflation lines when inflation is blank');
});

test('yearly salary: 1,200,000 a year with 60,000 added = 5% and 105,000 a month', () => {
  const r = app.spec.compute({ salary: '1,200,000', period: 'year', mode: 'amount', value: '60000', inflation: '' });
  assert.equal(r.items[0].value, '105,000.00');
  assert.equal(r.items[4].value, '5.00%');
  assert.deepEqual(r.table.rows[1], ['Year', '1,200,000.00', '1,260,000.00', '60,000.00']);
});

test('raise below inflation and a pay cut are shown plainly', () => {
  const below = app.spec.compute({ ...form, value: '5', inflation: '12' });
  assert.equal(below.items[5].value, '−6.25% (you can buy less than before)'); // 1.05 / 1.12 - 1 = -0.0625
  const cut = app.spec.compute({ ...form, value: '-10', inflation: '' });
  assert.equal(cut.items[2].label, 'Monthly cut');
  assert.equal(cut.items[0].value, '90,000.00');
  assert.equal(app.realRaise(10, 10), 0);
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => app.spec.compute({ ...form, salary: '0' }), /greater than 0/);
  assert.throws(() => app.spec.compute({ ...form, salary: 'many' }), /valid number for Current salary/);
  assert.throws(() => app.spec.compute({ ...form, value: '-100' }), /at least -90/);
  assert.throws(() => app.spec.compute({ ...form, inflation: 'high' }), /valid number for Inflation/);
  assert.throws(() => app.spec.compute({ ...form, mode: 'new', value: '0' }), /greater than 0/);
  assert.throws(() => app.spec.compute({ ...form, period: 'week' }), /per month or per year/);
});
