const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');

const holdings = [
  { name: 'OGDC', shares: '100', price: '200', dps: '50%', perYear: '4', cost: '' },
  { name: 'HBL', shares: '50', price: '250', dps: '4.5', perYear: '4', cost: '' }
];

test('hand-checked portfolio: OGDC 100 @ 200 (50% x Rs 10, quarterly) and HBL 50 @ 250 (Rs 4.5 quarterly)', () => {
  // OGDC: 5 x 4 = 20 a year -> 2,000 income, yield 10%; HBL: 18 a year -> 900, 7.2%
  // value 20,000 + 12,500 = 32,500; income 2,900; yield 8.92%; tax 15% = 435 -> net 2,465, 205.42 a month
  const r = app.spec.compute({ holdings, face: '10', tax: '15' });
  assert.equal(r.items[0].value, '8.92%');
  assert.equal(r.items[1].value, '2,900.00');
  assert.equal(r.items[2].value, '2,465.00 a year, 205.42 a month');
  assert.equal(r.items[4].value, '32,500.00');
  assert.deepEqual(r.table.rows[0].slice(0, 4), ['OGDC', '20,000.00', '20.00', '10.00%']);
  assert.equal(r.table.rows[1][3], '7.20%');
});

test('percent dividends use the face value; Rs prefix is accepted', () => {
  assert.equal(app.dividendPerShare('150%', 10, 'x'), 15);
  assert.equal(app.dividendPerShare('25%', 5, 'x'), 1.25);
  assert.equal(app.dividendPerShare('Rs 7.5', 10, 'x'), 7.5);
});

test('yield on cost when every holding has a cost', () => {
  // bought at 100: dividend 10 a year -> 10% on cost, 5% on price 200
  const r = app.spec.compute({ holdings: [{ name: 'X', shares: '10', price: '200', dps: '10', perYear: '1', cost: '100' }], face: '10', tax: '0' });
  assert.equal(r.items[0].value, '5.00%');
  assert.equal(r.items[5].label, 'Yield on what you paid');
  assert.equal(r.items[5].value, '10.00%');
  assert.equal(r.table.rows[0][4], '10.00%');
});

test('zero dividends give a 0% yield, not an error', () => {
  const r = app.spec.compute({ holdings: [{ name: 'Y', shares: '10', price: '50', dps: '0', perYear: '1' }], face: '10', tax: '15' });
  assert.equal(r.items[0].value, '0.00%');
  assert.equal(r.items[1].value, '0.00');
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => app.spec.compute({ holdings: [], face: '10', tax: '15' }), /at least one holding/);
  assert.throws(() => app.spec.compute({ holdings: [{ name: 'Z', shares: 'ten', price: '5', dps: '1' }], face: '10', tax: '15' }), /valid number for Z shares/);
  assert.throws(() => app.spec.compute({ holdings: [{ name: 'Z', shares: '10', price: '0', dps: '1' }], face: '10', tax: '15' }), /greater than 0/);
  assert.throws(() => app.spec.compute({ holdings: [{ name: 'Z', shares: '10', price: '5', dps: 'abc%' }], face: '10', tax: '15' }), /valid number for Z dividend/);
  assert.throws(() => app.spec.compute({ holdings, face: '10', tax: '120' }), /at most 100/);
});
