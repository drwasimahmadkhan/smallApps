const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const items = [
  { item: 'Rice 25 kg bag', onHand: '4', reorder: '5', upTo: '20', cost: '7,500', daily: '0.5' },
  { item: 'Cooking oil 5 L', onHand: '0', reorder: '3', upTo: '12', cost: '2,900', daily: '' },
  { item: 'Sugar 1 kg', onHand: '40', reorder: '20', upTo: '60', cost: '150', daily: '4' }];
const base = { items, show: 'all', sort: 'status', currency: 'Rs' };

test('hand example: rice and oil flagged; orders 16 x 7,500 + 12 x 2,900 = 154,800; stock value 30,000 + 6,000 = 36,000', () => {
  const r = app.spec.compute(base);
  assert.equal(r.items[0].value, '2 of 3: Rice 25 kg bag, Cooking oil 5 L');
  assert.equal(r.items[1].value, '1: Cooking oil 5 L');
  assert.equal(r.items[2].value, 'Rs 154,800.00');
  assert.equal(r.items[3].value, 'Rs 36,000.00');
});
test('table: most urgent first, with order quantity and days left (4 / 0.5 = 8, 40 / 4 = 10)', () => {
  const r = app.spec.compute(base);
  assert.deepEqual(r.table.rows, [
    ['Cooking oil 5 L', '0', '3', 'Out of stock', '12', '—', '0.00'],
    ['Rice 25 kg bag', '4', '5', 'Reorder', '16', '8.0', '30,000.00'],
    ['Sugar 1 kg', '40', '20', 'OK', '—', '10.0', '6,000.00']]);
});
test('stock exactly at the reorder level is flagged; alerts-only view hides OK items', () => {
  const r = app.spec.compute({ ...base, show: 'alerts', items: [{ item: 'Tea', onHand: '10', reorder: '10', upTo: '30', cost: '', daily: '' }, { item: 'Salt', onHand: '11', reorder: '10', upTo: '', cost: '', daily: '' }] });
  assert.deepEqual(r.table.rows, [['Tea', '10', '10', 'Reorder', '20', '—', '0.00']]);
  const ok = app.spec.compute({ ...base, show: 'alerts', items: [{ item: 'Salt', onHand: '11', reorder: '10' }] });
  assert.equal(ok.items[0].value, 'None of 1');
  assert.equal(ok.table.rows[0][0], 'Nothing to reorder');
});
test('decimal stock in kg works without floating noise', () => {
  const [x] = app.check([{ item: 'Daal', onHand: '2.3', reorder: '5', upTo: '10.1', cost: '300', daily: '' }]);
  assert.equal(x.order, 7.8);
  assert.equal(x.orderCost, 234000);
});
test('refuses bad input with a friendly message', () => {
  assert.throws(() => app.spec.compute({ ...base, items: [] }), /at least one item/);
  assert.throws(() => app.spec.compute({ ...base, items: [{ item: 'A', onHand: 'ten', reorder: '1' }] }), /valid number for line 1 stock on hand/);
  assert.throws(() => app.spec.compute({ ...base, items: [{ item: 'A', onHand: '-1', reorder: '1' }] }), /at least 0/);
  assert.throws(() => app.spec.compute({ ...base, items: [{ item: 'A', onHand: '1', reorder: '5', upTo: '2' }] }), /at least the reorder level/);
  assert.throws(() => app.spec.compute({ ...base, items: [{ item: 'A', onHand: '1', reorder: '1' }, { item: 'a', onHand: '1', reorder: '1' }] }), /listed twice/);
  assert.throws(() => app.spec.compute({ ...base, items: [{ item: '', onHand: '1', reorder: '1' }] }), /item name/);
  assert.throws(() => app.spec.compute({ ...base, sort: 'x' }), /valid sort order/);
});
