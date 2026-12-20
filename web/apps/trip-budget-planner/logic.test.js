const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const base = o => Object.assign({ start: '2026-12-24', days: '5', nights: '', people: '4', costs: JSON.parse(JSON.stringify(app.spec.inputs[4].value)), buffer: '10', budget: '250000' }, o);

// By hand: rooms 8,000 x 2 x 4 nights = 64,000; food 2,500 x 4 x 5 = 50,000; car 12,000 x 5 = 60,000; fuel 30,000; tickets 3,000 x 4 = 12,000
test('defaults by hand: 216,000 plan + 10% = 237,600; 59,400 each', () => {
  const r = app.spec.compute(base());
  assert.equal(r.items[0].value, 'Rs 237,600 (plan Rs 216,000 + buffer Rs 21,600)');
  assert.equal(r.items[1].value, 'Rs 59,400');
  assert.equal(r.items[2].value, 'Rs 47,520 (Rs 11,880 per person)');
  assert.equal(r.items[3].value, 'Thursday, 24 December 2026 to Monday, 28 December 2026, 4 nights');
  assert.equal(r.items[4].value, 'Hotel rooms: Rs 64,000 (30%)');
  assert.equal(r.items[5].value, 'Rs 12,400');
});

test('day by day: day 1 = 22,000 + 16,000 + 42,000; last day has no night', () => {
  const r = app.spec.compute(base());
  assert.deepEqual(r.table.rows[0], ['1', 'Thu 2026-12-24', '22,000', '16,000', '42,000', '80,000', '80,000']);
  assert.deepEqual(r.table.rows[4], ['5', 'Mon 2026-12-28', '22,000', '0', '0', '22,000', '216,000']);
});

test('over budget, no buffer, nights given and a one-day trip', () => {
  const r = app.spec.compute(base({ buffer: '', budget: '200000', nights: '5' }));
  // one more night: 216,000 + 16,000 = 232,000, 32,000 over -> 6,400 a day
  assert.equal(r.items[0].value, 'Rs 232,000');
  assert.equal(r.items[5].label, 'Over your budget');
  assert.equal(r.items[5].value, 'Rs 32,000; cut about Rs 6,400 a day to fit');
  const day = app.spec.compute(base({ days: '1', budget: '' }));
  assert.equal(day.items[3].value, 'Thursday, 24 December 2026 to Thursday, 24 December 2026, 0 nights');
  assert.equal(day.items.length, 5);
});

test('refuses impossible nights and bad input with a clear message', () => {
  assert.throws(() => app.spec.compute(base({ nights: '6' })), /at most 5 nights/);
  assert.throws(() => app.spec.compute(base({ days: '0' })), /at least 1/);
  assert.throws(() => app.spec.compute(base({ people: '2.5' })), /whole number/);
  assert.throws(() => app.spec.compute(base({ start: '2026-02-30' })), /not a real calendar date/);
  assert.throws(() => app.spec.compute(base({ costs: [{ item: 'Hotel', amount: 'cheap', basis: 'night' }] })), /valid number for the amount for Hotel/);
  assert.throws(() => app.spec.compute(base({ costs: [{ item: 'Hotel', amount: '100', basis: 'weekly' }] })), /Choose a valid way Hotel is counted/);
  assert.throws(() => app.spec.compute(base({ costs: [] })), /at least one cost/);
});
