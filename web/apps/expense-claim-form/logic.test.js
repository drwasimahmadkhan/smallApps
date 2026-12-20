const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const lines = [
  { date: '2026-12-08', cat: 'travel', desc: 'Bus ticket', amount: '2,100', receipt: 'yes' },
  { date: '2026-12-02', cat: 'travel', desc: 'Taxi', amount: '1,250', receipt: 'yes' },
  { date: '2026-12-03', cat: 'meals', desc: 'Client lunch', amount: '3,400', receipt: 'yes' },
  { date: '2026-12-05', cat: 'fuel', desc: 'Petrol', amount: '4,000', receipt: 'no' }];
const base = { employee: 'Hira Aslam', dept: 'Sales', purpose: '', date: '2026-12-10', currency: 'Rs', advance: '5,000', lines };

test('hand example: 2,100 + 1,250 + 3,400 + 4,000 = 10,750; less 5,000 advance = 5,750 payable', () => {
  const r = app.spec.compute(base);
  assert.equal(r.items[0].label, 'Payable to employee');
  assert.equal(r.items[0].value, 'Rs 5,750.00');
  assert.equal(r.items[1].value, 'Rs 10,750.00 (4 expenses)');
  assert.equal(r.items[3].value, '1, worth Rs 4,000.00');
});
test('category totals and shares: travel 3,350 (31.2%), fuel 4,000 (37.2%), meals 3,400 (31.6%)', () => {
  const r = app.spec.compute(base);
  assert.deepEqual(r.table.rows, [['Travel and transport', '2', '3,350.00', '31.2%'], ['Fuel / mileage', '1', '4,000.00', '37.2%'], ['Meals and entertainment', '1', '3,400.00', '31.6%']]);
});
test('form lists expenses by date and marks missing receipts', () => {
  const r = app.spec.compute(base);
  assert.match(r.text, /2 Dec 2026 +Travel and transport +Taxi +1,250\.00\n3 Dec 2026/);
  assert.match(r.text, /Petrol \(no receipt\)/);
  assert.match(r.text, /Payable to employee +Rs 5,750\.00/);
});
test('an advance larger than the claim is money to return', () => {
  const r = app.spec.compute({ ...base, advance: '12,000' });
  assert.equal(r.items[0].label, 'Employee returns to company');
  assert.equal(r.items[0].value, 'Rs 1,250.00');
  assert.match(r.text, /To be returned by employee +Rs 1,250\.00/);
});
test('refuses bad input with a friendly message', () => {
  assert.throws(() => app.spec.compute({ ...base, lines: [] }), /at least one expense/);
  assert.throws(() => app.spec.compute({ ...base, lines: [{ date: '2026-12-11', cat: 'travel', desc: 'Taxi', amount: '5' }] }), /after the claim date/);
  assert.throws(() => app.spec.compute({ ...base, lines: [{ date: '2026-12-01', cat: 'travel', desc: 'Taxi', amount: '0' }] }), /greater than 0/);
  assert.throws(() => app.spec.compute({ ...base, lines: [{ date: '', cat: 'travel', desc: 'Taxi', amount: '50' }] }), /valid date for the date on line 1/);
  assert.throws(() => app.spec.compute({ ...base, lines: [{ date: '2026-12-01', cat: 'party', desc: 'X', amount: '50' }] }), /valid category/);
  assert.throws(() => app.spec.compute({ ...base, advance: 'some' }), /valid number for Advance/);
  assert.throws(() => app.spec.compute({ ...base, employee: '' }), /employee name/);
});
