const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const defaults = () => JSON.parse(JSON.stringify(Object.fromEntries(app.spec.inputs.map(i => [i.id, i.value]))));

test('defaults by hand: 120 + 85 + 169 = 374 AED × 76.5 = 28,611; 10 USD × 280 = 2,800; + 15,000 = 46,411', () => {
  const r = app.spec.compute(defaults());
  assert.equal(r.items[0].value, 'PKR 46,411.00');
  assert.equal(r.items[1].value, 'PKR 13,589.00 (77% used)'); // 60,000 - 46,411; 46,411 / 60,000 = 77.4%
  assert.equal(r.items[2].value, 'PKR 15,470.33 over 3 days (2027-06-10 to 2027-06-12)'); // 46,411 / 3 = 15,470.33
  assert.equal(r.items[3].value, 'PKR 15,728.50 on 2027-06-11'); // 169 × 76.5 = 12,928.50 + 2,800
  assert.equal(r.items[4].value, 'AED 374.00 · USD 10.00 · PKR 15,000.00');
  assert.deepEqual(r.bars.map(b => [b.label, b.display]).slice(0, 2), [['Shopping', '15,000.00 (32%)'], ['Tickets & sightseeing', '12,928.50 (28%)']]);
  assert.equal(r.table.rows[4][5], '46,411.00');
});

test('rows are listed by date with a running total; blank currency means home; over budget is shown', () => {
  const v = defaults();
  v.budget = '1,000';
  v.log = [{ date: '2027-06-12', cat: 'food', what: 'Lunch', amount: '700', cur: '' }, { date: '2027-06-11', cat: 'stay', what: '', amount: '2.5', cur: 'usd' }];
  const r = app.spec.compute(v);
  assert.deepEqual(r.table.rows.map(x => [x[0], x[2], x[4], x[5]]), [['2027-06-11', 'Stay', '700.00', '700.00'], ['2027-06-12', 'Lunch', '700.00', '1,400.00']]);
  assert.equal(r.items[1].label, 'Over budget by');
  assert.equal(r.items[1].value, 'PKR 400.00 (140% used)');
  assert.equal(r.items[2].value, 'PKR 700.00 over 2 days (2027-06-11 to 2027-06-12)');
});

test('rates: lakh-grouped amounts, colon or space forms, no budget', () => {
  const rates = app.parseRates('SAR: 74.6; GBP 355.25\nEUR = 1,005', 'PKR');
  assert.equal(rates.get('SAR'), 74.6);
  assert.equal(rates.get('GBP'), 355.25);
  assert.equal(rates.get('EUR'), 1005);
  const v = defaults();
  v.budget = '';
  v.log = [{ date: '2027-01-01', cat: 'fees', what: 'Visa', amount: '1,25,000', cur: 'PKR' }];
  const r = app.spec.compute(v);
  assert.equal(r.items[0].value, 'PKR 1,25,000.00');
  assert.equal(r.items[1].label, 'Per day');
  assert.equal(app.spec.compute(Object.assign(v, { budget: '0' })).items[1].value, 'PKR 1,25,000.00'); // a zero budget shows no percentage
});

test('bad input is refused with a friendly message', () => {
  const one = o => Object.assign(defaults(), { log: [Object.assign({ date: '2027-06-10', cat: 'food', what: 'x', amount: '10', cur: 'AED' }, o)] });
  assert.throws(() => app.spec.compute(one({ cur: 'EUR' })), /no rate. Add EUR/);
  assert.throws(() => app.spec.compute(one({ amount: '-5' })), /greater than 0/);
  assert.throws(() => app.spec.compute(one({ amount: '5,0' })), /Commas/);
  assert.throws(() => app.spec.compute(one({ date: '10/06/2027' })), /date of expense 1/);
  assert.throws(() => app.spec.compute(one({ cat: 'bribes' })), /Choose a valid category/);
  assert.throws(() => app.spec.compute(Object.assign(one({}), { rates: 'AED = 76, AED = 77' })), /two rates/);
  assert.throws(() => app.spec.compute(Object.assign(one({}), { rates: 'AED = zero' })), /valid number/);
  assert.throws(() => app.spec.compute(Object.assign(one({}), { rates: 'PKR = 1' })), /home currency/);
  assert.throws(() => app.spec.compute(Object.assign(one({}), { home: 'Rupees' })), /3-letter code/);
  assert.throws(() => app.spec.compute(Object.assign(defaults(), { log: [] })), /at least one expense/);
});
