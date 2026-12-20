const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const base = () => {
  const v = {};
  for (const i of app.spec.inputs) v[i.id] = JSON.parse(JSON.stringify(i.value));
  return v;
};

test('every month: Nov 76,500 + Dec 84,200 = 160,700, average 80,350 (worked by hand)', () => {
  const r = app.spec.compute(base());
  assert.equal(r.items[0].value, 'Rs 160,700.00');
  assert.equal(r.items[1].value, '7');
  assert.equal(r.items[2].value, 'Rent: Rs 90,000.00 (56.0%)');
  assert.equal(r.items[3].value, 'Rs 106,700.00 (66.4%)');
  assert.equal(r.items[5].value, 'Rs 8,000.00 (5.0%)');
  assert.equal(r.items[6].value, 'Rs 80,350.00 over 2 months');
  assert.deepEqual(r.table.rows, [['2026-11', '76,500.00', '3', '13,500.00 left'], ['2026-12', '84,200.00', '4', '5,800.00 left']]);
});

test('one month: December against a 90,000 budget leaves 5,800 (93.6% used)', () => {
  const r = app.spec.compute(Object.assign(base(), { month: '2026-12' }));
  assert.equal(r.items[0].value, 'Rs 84,200.00');
  assert.equal(r.items.find(i => i.label === 'Budget left this month').value, 'Rs 5,800.00 (93.6% used)');
  assert.deepEqual(r.table.rows.map(x => x[5]), ['45,000.00', '69,000.00', '77,000.00', '84,200.00']);
  const over = app.spec.compute(Object.assign(base(), { month: '2026-12', budget: '80000' }));
  assert.equal(over.items.find(i => i.label === 'Over budget this month').value, 'Rs 4,200.00 (105.3% used)');
});

test('a month with nothing logged shows zero, names match case-insensitively, rows are sorted by date', () => {
  const r = app.spec.compute(Object.assign(base(), { month: '2027-01' }));
  assert.equal(r.items[0].value, 'Rs 0.00');
  assert.equal(r.items[2].value, '—');
  const s = app.spec.compute({ members: 'Ali, Zara', month: '2026-01', budget: '', log: [
    { date: '2026-01-20', paidBy: 'zara', category: 'health', amount: '1,500.50' }, { date: '2026-01-02', paidBy: 'ALI', category: 'eating', amount: '999.50' }] });
  assert.deepEqual(s.table.rows.map(x => [x[0], x[1]]), [['2026-01-02', 'Ali'], ['2026-01-20', 'Zara']]);
  assert.equal(s.items[0].value, 'Rs 2,500.00');
});

test('refuses unknown payers, bad dates, bad amounts and a bad month with a clear message', () => {
  const row = o => Object.assign(base(), { log: [Object.assign({ date: '2026-12-01', paidBy: 'Ammi', category: 'groceries', amount: '100' }, o)] });
  assert.throws(() => app.spec.compute(row({ paidBy: 'Uncle' })), /"Uncle" is not in the family members list/);
  assert.throws(() => app.spec.compute(row({ date: '2026-02-30' })), /not a real calendar date/);
  assert.throws(() => app.spec.compute(row({ amount: 'abc' })), /valid number for the amount on row 1/);
  assert.throws(() => app.spec.compute(row({ amount: '-5' })), /greater than 0/);
  assert.throws(() => app.spec.compute(row({ category: 'toString' })), /Choose a valid category/);
  assert.throws(() => app.spec.compute(Object.assign(base(), { month: '2026-13' })), /YYYY-MM/);
  assert.throws(() => app.spec.compute(Object.assign(base(), { log: [] })), /at least one expense/);
  assert.throws(() => app.spec.compute(Object.assign(base(), { members: 'Ali, ali' })), /different name/);
});
