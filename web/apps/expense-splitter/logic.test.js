const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const people = 'Ali, Sara, Bilal';

test('one payer: B and C each pay A their third', () => {
  const { bal } = app.balances(['A', 'B', 'C'], [{ payer: 'A', amount: 90 }]);
  assert.deepEqual(app.settle(bal), [{ from: 'B', to: 'A', amount: 30 }, { from: 'C', to: 'A', amount: 30 }]);
});
test('defaults by hand: 12,000 / 3 = 4,000 each; Bilal pays Ali 4,000 and Sara pays Ali 1,000', () => {
  const r = app.spec.compute({ people, expenses: [{ what: 'Hotel', payer: 'Ali', amount: '9000' }, { what: 'Food', payer: 'Sara', amount: '3000' }] });
  assert.equal(r.items[0].value, '12,000.00');
  assert.equal(r.items[1].value, '4,000.00');
  assert.equal(r.items[2].value, 'paid 9,000.00, share 4,000.00, gets back 5,000.00');
  assert.deepEqual(r.table.rows, [['Bilal', 'Ali', '4,000.00'], ['Sara', 'Ali', '1,000.00']]);
});
test('uneven cents always balance to zero (100 split three ways)', () => {
  const { bal } = app.balances(['A', 'B', 'C'], [{ payer: 'A', amount: 100 }]);
  assert.equal(Math.round([...bal.values()].reduce((a, b) => a + b, 0) * 100), 0);
  assert.deepEqual(app.settle(bal), [{ from: 'B', to: 'A', amount: 33.33 }, { from: 'C', to: 'A', amount: 33.33 }]);
});
test('payments always settle every balance', () => {
  const { bal } = app.balances(['A', 'B', 'C', 'D'], [{ payer: 'A', amount: 100 }, { payer: 'B', amount: 37.5 }, { payer: 'C', amount: 10.01 }]);
  const net = {};
  for (const t of app.settle(bal)) { net[t.from] = (net[t.from] || 0) - t.amount; net[t.to] = (net[t.to] || 0) + t.amount; }
  for (const [p, b] of bal) assert.ok(Math.abs((net[p] || 0) - b) < 0.005, p);
});
test('an expense shared by only some people is split among them', () => {
  const r = app.spec.compute({ people, expenses: [{ what: 'Dinner', payer: 'Sara', amount: '300', among: 'ali, Sara' }] });
  assert.deepEqual(r.table.rows, [['Ali', 'Sara', '150.00']]);
  assert.equal(r.items[4].value, 'paid 0.00, share 0.00, settled');
});
test('names are matched case-insensitively', () => {
  const r = app.spec.compute({ people: 'Ali, Sara', expenses: [{ what: 'x', payer: 'ali', amount: '10' }] });
  assert.deepEqual(r.table.rows[0], ['Sara', 'Ali', '5.00']);
});
test('reports unknown people, duplicates, negatives and empty lists', () => {
  assert.throws(() => app.spec.compute({ people: 'A, B', expenses: [{ what: 'x', payer: 'Z', amount: '5' }] }), /not in the people list/);
  assert.throws(() => app.spec.compute({ people: 'A, B', expenses: [{ what: 'x', payer: 'A', amount: '5', among: 'Q' }] }), /not in the people list/);
  assert.throws(() => app.spec.compute({ people: 'A, a', expenses: [] }), /different name/);
  assert.throws(() => app.spec.compute({ people: 'A, B', expenses: [{ what: 'x', payer: 'A', amount: '-5' }] }), /at least 0/);
  assert.throws(() => app.spec.compute({ people: 'A', expenses: [] }), /two people/);
  assert.throws(() => app.spec.compute({ people: 'A, B', expenses: [] }), /at least one expense/);
});
test('re-audit by hand: 1,000.50 paid by Ali for Ali and Bilal only, 299.99 by Sara for all three', () => {
  // 299.99 / 3 = 99.99 each with 2 cents left over, which go to the first two sharers (Ali, Sara): 100.00, 100.00, 99.99
  // Ali: paid 1,000.50, share 500.25 + 100.00 = 600.25 -> gets back 400.25
  // Sara: paid 299.99, share 100.00 -> gets back 199.99; Bilal: share 500.25 + 99.99 = 600.24 -> owes 600.24
  const r = app.spec.compute({ people, expenses: [{ what: 'Hotel', payer: 'Ali', amount: '1,000.50', among: 'Ali, Bilal' }, { what: 'Snacks', payer: 'Sara', amount: '299.99' }] });
  assert.equal(r.items[0].value, '1,300.49');
  assert.equal(r.items[2].value, 'paid 1,000.50, share 600.25, gets back 400.25');
  assert.equal(r.items[3].value, 'paid 299.99, share 100.00, gets back 199.99');
  assert.equal(r.items[4].value, 'paid 0.00, share 600.24, owes 600.24');
  assert.deepEqual(r.table.rows, [['Bilal', 'Ali', '400.25'], ['Bilal', 'Sara', '199.99']]);
});
