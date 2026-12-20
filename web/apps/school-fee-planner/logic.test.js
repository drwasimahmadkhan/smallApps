const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const base = o => Object.assign({ fees: JSON.parse(JSON.stringify(app.spec.inputs[0].value)), months: '12', terms: '3', rise: '10' }, o);

test('defaults by hand: Ayesha 144,000 + 72,000 + 18,000 = 234,000; Hamza 108,000 + 15,000 + 14,000 = 137,000', () => {
  const r = app.spec.compute(base());
  assert.deepEqual(r.table.rows[0], ['Ayesha', 'Rs 18,000', 'Rs 78,000', 'Rs 0', 'Rs 234,000']);
  assert.deepEqual(r.table.rows[1], ['Hamza', 'Rs 9,000', 'Rs 41,000', 'Rs 14,000', 'Rs 137,000']);
  assert.equal(r.items[0].value, 'Rs 371,000 (incl. Rs 14,000 one-off)');
  assert.equal(r.items[1].value, 'Rs 119,000, plus one-off costs');
  assert.equal(r.items[2].value, 'Rs 30,917');
  assert.equal(r.items[3].value, 'Rs 392,700 (repeating fees only)');
  assert.equal(r.items[4].value, 'Rs 12,000 a year');
});

test('per-term fees, 10 billed months and quarters', () => {
  const r = app.spec.compute({ months: '10', terms: '4', rise: '0', fees: [
    { child: 'Zain', item: 'Tuition', amount: '9000', often: 'monthly' }, { child: 'zain', item: 'Exam fee', amount: '2500', often: 'term' }] });
  // 9,000 x 10 = 90,000 + 2,500 x 4 = 10,000 -> 100,000 a year, 25,000 a quarter
  assert.equal(r.items[0].value, 'Rs 100,000');
  assert.equal(r.items[1].value, 'Rs 25,000');
  assert.equal(r.table.rows.length, 1);
  assert.equal(r.items.length, 5);
});

test('two terms and a full scholarship', () => {
  const r = app.spec.compute({ months: '12', terms: '2', rise: '', fees: [{ child: 'Sana', item: 'Tuition', amount: '20000', often: 'monthly', discount: '100' }, { child: 'Sana', item: 'Lab', amount: '6000', often: 'yearly', discount: '' }] });
  assert.equal(r.items[0].value, 'Rs 6,000');
  assert.equal(r.items[1].value, 'Rs 3,000');
  assert.equal(r.items[4].value, 'Rs 240,000 a year');
});

test('refuses missing names, bad amounts, discounts and term counts', () => {
  const one = o => base({ fees: [Object.assign({ child: 'A', item: 'Tuition', amount: '1000', often: 'monthly' }, o)] });
  assert.throws(() => app.spec.compute(one({ child: '' })), /needs the child/);
  assert.throws(() => app.spec.compute(one({ amount: 'free' })), /valid number for the amount of Tuition for A/);
  assert.throws(() => app.spec.compute(one({ discount: '120' })), /at most 100/);
  assert.throws(() => app.spec.compute(one({ often: 'daily' })), /Choose a valid payment frequency/);
  assert.throws(() => app.spec.compute(base({ terms: '5' })), /Choose a valid number of terms/);
  assert.throws(() => app.spec.compute(base({ months: '13' })), /at most 12/);
  assert.throws(() => app.spec.compute(base({ fees: [] })), /at least one fee/);
});
