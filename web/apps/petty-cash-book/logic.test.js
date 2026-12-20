const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const entries = [
  { date: '2026-12-01', voucher: 'PC-01', desc: 'Tea and milk', head: 'Pantry', type: 'out', amount: '850' },
  { date: '2026-12-05', voucher: 'PC-04', desc: 'Electrician', head: 'Repairs', type: 'out', amount: '1,500' },
  { date: '2026-12-02', voucher: 'PC-02', desc: 'Courier', head: 'Postage', type: 'out', amount: '1,200' },
  { date: '2026-12-03', voucher: '', desc: 'Top-up', head: '', type: 'in', amount: '5,000' },
  { date: '2026-12-04', voucher: 'PC-03', desc: 'Stationery', head: 'Stationery', type: 'out', amount: '2,345.50' }];
const base = { opening: '10,000', float: '15,000', currency: 'Rs', entries };

test('hand example: 10,000 + 5,000 in - 5,895.50 out = 9,104.50; top-up to 15,000 is 5,895.50', () => {
  const r = app.spec.compute(base);
  assert.equal(r.items[0].value, 'Rs 9,104.50');
  assert.equal(r.items[1].value, 'Rs 5,895.50');
  assert.equal(r.items[2].value, 'Rs 5,000.00');
  assert.equal(r.items[3].value, 'Rs 5,895.50');
  assert.equal(r.items[4].value, 'Stationery 2,345.50; Repairs 1,500.00; Postage 1,200.00; Pantry 850.00');
});
test('entries are put in date order with a running balance', () => {
  const r = app.spec.compute(base);
  assert.deepEqual(r.table.rows.map(x => [x[0], x[5]]), [['', '10,000.00'], ['2026-12-01', '9,150.00'], ['2026-12-02', '7,950.00'], ['2026-12-03', '12,950.00'], ['2026-12-04', '10,604.50'], ['2026-12-05', '9,104.50']]);
});
test('no float, no entries and a box above its float', () => {
  const empty = app.spec.compute({ ...base, float: '', entries: [] });
  assert.equal(empty.items[0].value, 'Rs 10,000.00');
  assert.equal(empty.items[3].value, 'No fixed float given');
  assert.equal(app.spec.compute({ ...base, float: '8,000', entries: [] }).items[3].value, 'None; the box is Rs 2,000.00 over the float');
});
test('same-day entries keep the order typed, so cash in before cash out works', () => {
  const b = app.book({ opening: '0', entries: [{ date: '2026-12-01', desc: 'Cash from bank', type: 'in', amount: '500' }, { date: '2026-12-01', desc: 'Tea', type: 'out', amount: '500' }] });
  assert.equal(b.closing, 0);
});
test('refuses bad input with a friendly message', () => {
  assert.throws(() => app.spec.compute({ ...base, opening: '100', entries: [{ date: '2026-12-01', desc: 'Tea', type: 'out', amount: '150' }] }), /would be 50\.00 short/);
  assert.throws(() => app.spec.compute({ ...base, entries: [{ date: '01/12/2026', desc: 'Tea', type: 'out', amount: '15' }] }), /valid date/);
  assert.throws(() => app.spec.compute({ ...base, entries: [{ date: '2026-12-01', desc: '', type: 'out', amount: '15' }] }), /what the money was for/);
  assert.throws(() => app.spec.compute({ ...base, entries: [{ date: '2026-12-01', desc: 'Tea', type: 'out', amount: 'abc' }] }), /valid number/);
  assert.throws(() => app.spec.compute({ ...base, entries: [{ date: '2026-12-01', desc: 'Tea', type: 'loan', amount: '5' }] }), /valid in or out/);
  assert.throws(() => app.spec.compute({ ...base, opening: '-5' }), /at least 0/);
});
