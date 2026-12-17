const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const base = { from: 'Hamid Furniture', to: 'City School', number: 'QT-9', date: '2026-12-20', validDays: '15', currency: 'Rs',
  items: [{ desc: 'Chair', qty: '10', price: '4,500', disc: '5' }, { desc: 'Table', qty: '1', price: '18000', disc: '' }], extra: '750', tax: '0', terms: 'Delivery in 10 days' };

test('hand example: 45,000 less 5% = 42,750, plus 18,000, less 750 extra = 60,000', () => {
  const r = app.spec.compute(base);
  assert.equal(r.items[0].value, 'Rs 60,000.00');
  assert.equal(r.items[1].value, 'Rs 63,000.00');
  assert.equal(r.items[2].value, 'Rs 3,000.00 (4.8%)');
  assert.equal(r.items[5].value, 'Rupees Sixty Thousand Only');
  assert.match(r.text, /1 {3}Chair +10 +4,500\.00 +5% +42,750\.00/);
});
test('valid until is the quote date plus the validity days (20 Dec + 15 = 4 Jan)', () => {
  const r = app.spec.compute(base);
  assert.equal(r.items[4].value, 'Monday, 4 January 2027');
  assert.match(r.text, /valid for 15 days, until 4 Jan 2027/);
  assert.equal(app.spec.compute({ ...base, validDays: '1' }).items[4].value, 'Monday, 21 December 2026');
});
test('tax is charged on the amount after all discounts', () => {
  // 60,000 x 17% = 10,200 -> 70,200
  const r = app.spec.compute({ ...base, tax: '17' });
  assert.equal(r.items[3].value, 'Rs 10,200.00');
  assert.equal(r.items[0].value, 'Rs 70,200.00');
});
test('a 100% line discount gives a free item and rounding stays in paisa', () => {
  const q = app.quote({ ...base, extra: '', items: [{ desc: 'Free sample', qty: '1', price: '99', disc: '100' }, { desc: 'Pen', qty: '3', price: '33.33', disc: '10' }] });
  // 3 x 33.33 = 99.99; 10% = 10.00 (9.999 rounded) -> 89.99
  assert.equal(q.lines[0].net, 0);
  assert.equal(q.lines[1].net, 8999);
  assert.equal(q.total, 8999);
});
test('refuses bad input with a friendly message', () => {
  assert.throws(() => app.spec.compute({ ...base, extra: '70000' }), /more than the items are worth/);
  assert.throws(() => app.spec.compute({ ...base, validDays: '0' }), /at least 1/);
  assert.throws(() => app.spec.compute({ ...base, validDays: 'soon' }), /valid number/);
  assert.throws(() => app.spec.compute({ ...base, items: [{ desc: 'X', qty: '1', price: '10', disc: '150' }] }), /at most 100/);
  assert.throws(() => app.spec.compute({ ...base, items: [{ desc: 'X', qty: '1', price: '-10', disc: '' }] }), /at least 0/);
  assert.throws(() => app.spec.compute({ ...base, number: '' }), /quotation number/);
  assert.throws(() => app.spec.compute({ ...base, items: [{ desc: '', qty: '', price: '', disc: '' }] }), /at least one item/);
});
