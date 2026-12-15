const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
test('settles to the fair share', () => {
  const { bal } = app.balances(['A', 'B', 'C'], [{ payer: 'A', amount: 90 }]);
  const tx = app.settle(bal);
  assert.deepEqual(tx, [{ from: 'B', to: 'A', amount: 30 }, { from: 'C', to: 'A', amount: 30 }]);
});
test('payments always balance', () => {
  const { bal } = app.balances(['A', 'B', 'C', 'D'], [{ payer: 'A', amount: 100 }, { payer: 'B', amount: 37.5 }, { payer: 'C', amount: 10.01 }]);
  const tx = app.settle(bal);
  const net = {};
  for (const t of tx) { net[t.from] = (net[t.from] || 0) - t.amount; net[t.to] = (net[t.to] || 0) + t.amount; }
  for (const [p, b] of bal) assert.ok(Math.abs((net[p] || 0) - b) < 0.02, p);
});
test('unknown payer is reported', () => {
  assert.throws(() => app.spec.compute({ people: 'A, B', expenses: [{ what: 'x', payer: 'Z', amount: '5' }] }), /not in the people list/);
});
test('names are matched case-insensitively', () => {
  const r = app.spec.compute({ people: 'Ali, Sara', expenses: [{ what: 'x', payer: 'ali', amount: '10' }] });
  assert.deepEqual(r.table.rows[0], ['Sara', 'Ali', '5.00']);
});
