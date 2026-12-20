const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');

const subs = app.spec.inputs[0].value;
const base = { subs, limit: '500', currency: 'Rs' };

test('hand-checked sample: 85,548 a year, cut the gym and the unused magazine', () => {
  // 1,100x12 = 13,200; 479x12 = 5,748; 5,000x12 = 60,000; 3,000x1 = 3,000; 300x12 = 3,600 -> 85,548 (7,129 a month)
  const r = app.spec.compute(base);
  assert.equal(r.items[0].value, 'Rs 85,548.00');
  assert.equal(r.items[1].value, 'Rs 7,129.00');
  assert.equal(r.items[2].value, 'Rs 63,600.00 (Gym, Digital magazine)');
  assert.equal(r.items[3].value, '5, of which 2 flagged to cut');
  assert.deepEqual(r.table.rows.map(x => x[0]), ['Gym', 'Netflix', 'YouTube Premium', 'Digital magazine', 'Cloud storage']);
});

test('cost per use and verdicts', () => {
  const rows = app.spec.compute(base).table.rows;
  // gym: 5,000 / 2 uses = 2,500 per use, over the 500 limit
  assert.deepEqual(rows[0].slice(4), ['2,500.00', 'Cut: 2,500.00 per use is over your limit']);
  // netflix 1,100 / 8 = 137.50, but two video services overlap
  assert.deepEqual(rows[1].slice(4), ['137.50', 'Review: 2 subscriptions in Video']);
  assert.deepEqual(rows[3].slice(4), ['unused', 'Cut: not used']);
  // cloud: 3,000 a year = 250 a month, / 30 = 8.33
  assert.deepEqual(rows[4].slice(2), ['3,000.00', '250.00', '8.33', 'Keep']);
});

test('weekly plans, unknown usage and no limit', () => {
  const r = app.spec.compute({ subs: [{ name: 'Newspaper', cost: '100', cycle: 'week', uses: '', category: '' }, { name: 'Gym', cost: '5000', cycle: 'month', uses: '2' }], limit: '0', currency: '' });
  // 100 x 52 = 5,200 a year = 433.33 a month
  const paper = r.table.rows.find(x => x[0] === 'Newspaper');
  assert.deepEqual(paper.slice(1), ['Weekly', '5,200.00', '433.33', '—', 'Keep? (add how often you use it)']);
  assert.equal(r.table.rows.find(x => x[0] === 'Gym')[5], 'Keep');
  assert.equal(r.items[2].value, 'nothing flagged to cut');
  assert.equal(r.items[0].value, '65,200.00');
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => app.spec.compute({ ...base, subs: [] }), /at least one subscription/);
  assert.throws(() => app.spec.compute({ ...base, subs: [{ name: 'X', cost: 'free', cycle: 'month' }] }), /valid number for X price/);
  assert.throws(() => app.spec.compute({ ...base, subs: [{ name: 'X', cost: '100', cycle: 'month', uses: '-2' }] }), /X times used must be at least 0/);
  assert.throws(() => app.spec.compute({ ...base, subs: [{ name: 'X', cost: '100', cycle: 'daily' }] }), /how often it is billed/);
  assert.throws(() => app.spec.compute({ ...base, limit: 'cheap' }), /valid number/);
});
