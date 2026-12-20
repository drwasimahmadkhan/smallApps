const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const base = { buyer: 'Sunrise Textiles\nFaisalabad', supplier: 'Madina Packaging', shipTo: '', number: 'PO-12', date: '2026-12-17', deliverBy: '2026-12-24', terms: 'net30', currency: 'Rs',
  items: [{ item: 'Carton box', qty: '500', unit: 'pcs', price: '95' }, { item: 'Packing tape', qty: '48', unit: 'rolls', price: '180' }], tax: '18', freight: '1,500', notes: '' };

test('hand example: 47,500 + 8,640 = 56,140; tax 18% = 10,105.20; + freight 1,500 = 67,745.20', () => {
  const r = app.spec.compute(base);
  assert.equal(r.items[0].value, 'Rs 67,745.20');
  assert.equal(r.items[1].value, 'Rs 56,140.00');
  assert.equal(r.items[2].value, 'Rs 10,105.20');
  assert.equal(r.items[4].value, '2 items');
  assert.match(r.text, /2 {3}Packing tape +48 rolls +180\.00 +8,640\.00/);
});
test('delivery date and lead time; deliver-to falls back to the buyer address', () => {
  const r = app.spec.compute(base);
  assert.equal(r.items[3].value, 'Thursday, 24 December 2026 (7 days after the PO)');
  assert.match(r.text, /Deliver to:\n {2}Sunrise Textiles\n {2}Faisalabad/);
  assert.match(r.text, /Payment: Within 30 days of invoice/);
  const same = app.spec.compute({ ...base, deliverBy: '2026-12-17', shipTo: 'Warehouse 2' });
  assert.equal(same.items[3].value, 'Thursday, 17 December 2026 (0 days after the PO)');
  assert.match(same.text, /Deliver to:\n {2}Warehouse 2/);
});
test('fractional quantities in kg are priced to the paisa', () => {
  // 12.5 kg x 333.33 = 4,166.625 -> 4,166.63
  const po = app.order({ ...base, tax: '0', freight: '', items: [{ item: 'Thread', qty: '12.5', unit: 'kg', price: '333.33' }] });
  assert.equal(po.total, 416663);
  assert.equal(po.lines[0].unit, 'kg');
});
test('refuses bad input with a friendly message', () => {
  assert.throws(() => app.spec.compute({ ...base, deliverBy: '2026-12-10' }), /on or after the PO date/);
  assert.throws(() => app.spec.compute({ ...base, terms: 'never' }), /valid payment terms/);
  assert.throws(() => app.spec.compute({ ...base, supplier: '' }), /supplier name/);
  assert.throws(() => app.spec.compute({ ...base, items: [{ item: 'X', qty: '1,0', unit: '', price: '5' }] }), /Commas/);
  assert.throws(() => app.spec.compute({ ...base, freight: '-5' }), /at least 0/);
  assert.throws(() => app.spec.compute({ ...base, items: [{ item: 'X', qty: '1.2345', unit: '', price: '5' }] }), /at most 3 decimal places/);
});
