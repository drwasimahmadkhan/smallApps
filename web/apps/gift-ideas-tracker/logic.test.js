const test = require('node:test');
const assert = require('node:assert/strict');
const { spec } = require('./logic.js');
const gifts = JSON.parse(JSON.stringify(spec.inputs[0].value));
const run = v => spec.compute(Object.assign({ gifts, budget: '20000', only: '' }, v));
const item = (r, label) => (r.items.find(i => i.label === label) || {}).value;

test('defaults by hand: 4,500 + 6,000 + 1,500 + 2,000 = 14,000 to buy, 3,000 bought, 17,000 of a 20,000 budget', () => {
  const r = run({});
  assert.equal(item(r, 'Still to buy'), '4 ideas, Rs 14,000');
  assert.equal(item(r, 'Bought, waiting to give'), '1 gift, Rs 3,000');
  assert.equal(item(r, 'People'), '3');
  assert.equal(item(r, 'Budget left if you buy every idea'), 'Rs 3,000 (Rs 17,000 of Rs 20,000)');
});

test('warns when an idea was already given to that person (case ignored) or listed twice', () => {
  const r = run({});
  assert.equal(item(r, 'Check'), 'book for Ali: already given before (Birthday 2025)');
  const twice = run({ gifts: gifts.concat([{ person: 'sara', occasion: 'Eid', idea: 'Bangles ', price: '1800', status: 'idea' }]) });
  assert.match(item(twice, 'Check'), /Bangles for sara is listed twice/);
  assert.equal(item(twice, 'People'), '3'); // "sara" is the same person as "Sara"
});

test('per-person table, one-person view and the over-budget case', () => {
  const r = run({ budget: '15000' });
  assert.deepEqual(r.table.rows, [['Ammi', '1', 'Rs 4,500', '1', '0'], ['Ali', '2', 'Rs 7,500', '0', '1'], ['Sara', '1', 'Rs 2,000', '0', '0']]);
  assert.equal(item(r, 'Over budget if you buy every idea'), 'Rs 2,000 (Rs 17,000 of Rs 15,000)');
  const ali = run({ only: 'ali' });
  assert.equal(item(ali, 'Still to buy'), '2 ideas, Rs 7,500');
  assert.match(ali.text, /✓ given {2}Book \(Birthday 2025\) — Rs 1,200/);
});

test('ideas without a price are counted and flagged', () => {
  const r = run({ gifts: [{ person: 'Abba', idea: 'Kurta', price: '', status: 'idea' }], budget: '' });
  assert.equal(item(r, 'Still to buy'), '1 idea, Rs 0 (1 without a price)');
  assert.equal(r.items.length, 3);
});

test('refuses missing names, bad prices and unknown people with a friendly message', () => {
  assert.throws(() => run({ gifts: [{ person: '', idea: 'Pen', price: '100' }] }), /Row 1: who is the gift for/);
  assert.throws(() => run({ gifts: [{ person: 'Ali', idea: '', price: '100' }] }), /write the gift idea/);
  assert.throws(() => run({ gifts: [{ person: 'Ali', idea: 'Pen', price: 'cheap' }] }), /valid number for Row 1 price/);
  assert.throws(() => run({ gifts: [{ person: 'Ali', idea: 'Pen', price: '-1' }] }), /at least 0/);
  assert.throws(() => run({ only: 'Zara' }), /No gift ideas for "Zara"/);
  assert.throws(() => run({ gifts: [] }), /at least one gift idea/);
});
