const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, plan } = require('./logic.js');

test('2 members, 1,000 each, money worth 1% a month (12.6825% a year)', () => {
  // turn 1: 2,000 - (1,000 + 1,000 / 1.01) = 2,000 - 1,990.10 = +9.90
  // turn 2: 2,000 / 1.01 - 1,990.10 = 1,980.20 - 1,990.10 = -9.90
  const r = plan(['A', 'B'], 1000, (Math.pow(1.01, 12) - 1) * 100, 'month');
  assert.equal(r.pot, 2000);
  assert.ok(Math.abs(r.turns[0].gain - 9.90) < 0.005);
  assert.ok(Math.abs(r.turns[1].gain + 9.90) < 0.005);
});

test('at 0% everyone breaks even, and gains always sum to zero', () => {
  const zero = plan(['A', 'B', 'C', 'D'], 5000, 0, 'week');
  assert.ok(zero.turns.every(t => Math.abs(t.gain) < 1e-9));
  const r = plan(['A', 'B', 'C', 'D', 'E'], 5000, 20, 'month');
  assert.ok(Math.abs(r.turns.reduce((a, t) => a + t.gain, 0)) < 1e-6);
  assert.ok(r.turns[0].gain > 0 && r.turns[4].gain < 0);
});

test('schedule dates, pot and a member with two shares', () => {
  const c = spec.compute({ members: 'Ali\nSara\nAli', amount: '10,000', every: 'month', start: '2027-01-31', rate: '0' });
  assert.equal(c.items[0].value, 'Rs 30,000');
  assert.equal(c.items[1].value, '3, from 2027-01-31 to 2027-03-31');
  assert.deepEqual(c.table.rows.map(r => r[1]), ['2027-01-31', '2027-02-28', '2027-03-31']);
  assert.equal(c.items[6].label, 'Ali (2 shares)');
  assert.equal(c.items[6].value, 'turns 1, 3, pays Rs 20,000 a round, Rs 0 overall');
  const w = spec.compute({ members: 'A\nB', amount: '100', every: 'fortnight', start: '2027-01-01', rate: '0' });
  assert.equal(w.table.rows[1][1], '2027-01-15');
});

test('refuses bad input with a friendly message', () => {
  const b = { members: 'A\nB', amount: '1000', every: 'month', start: '2027-01-01', rate: '10' };
  assert.throws(() => spec.compute({ ...b, members: 'Only me' }), /at least two/);
  assert.throws(() => spec.compute({ ...b, amount: 'twenty' }), /valid number/);
  assert.throws(() => spec.compute({ ...b, amount: '0' }), /greater than 0/);
  assert.throws(() => spec.compute({ ...b, start: '2027-13-01' }), /real calendar date/);
  assert.throws(() => spec.compute({ ...b, rate: '-5' }), /at least 0/);
});
