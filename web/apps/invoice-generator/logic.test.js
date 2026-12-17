const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const base = { seller: 'Al-Noor Traders\nLahore', client: 'Bilal Ahmed', number: 'INV-7', date: '2026-12-17', dueDays: '15', currency: 'Rs',
  items: [{ desc: 'Chair', qty: '2', price: '1,500' }, { desc: 'Cushion', qty: '3', price: '250.50' }], discount: '10', tax: '18', delivery: '0', notes: '' };

test('hand example: 3,751.50 less 10% = 3,376.35, plus 18% tax 607.74 = 3,984.09', () => {
  const r = app.spec.compute(base);
  assert.equal(r.items[0].value, 'Rs 3,984.09');
  assert.equal(r.items[1].value, 'Rs 3,751.50');
  assert.equal(r.items[2].value, 'Rs 375.15');
  assert.equal(r.items[3].value, 'Rs 607.74');
  assert.equal(r.items[5].value, 'Rupees Three Thousand Nine Hundred Eighty Four and Nine Paisa Only');
  assert.match(r.text, /TOTAL DUE\s+Rs 3,984\.09/);
  assert.match(r.text, /Sales tax \(18%\)\s+Rs 607\.74/);
});
test('due date crosses the year: 17 Dec 2026 + 15 days = 1 Jan 2027; 0 days means on receipt', () => {
  assert.equal(app.spec.compute(base).items[4].value, 'Friday, 1 January 2027');
  const r = app.spec.compute({ ...base, dueDays: '0' });
  assert.equal(r.items[4].value, 'Thursday, 17 December 2026');
  assert.match(r.text, /on receipt/);
});
test('amount in words uses lakh and crore', () => {
  assert.equal(app.words(125000), 'One Lakh Twenty Five Thousand');
  assert.equal(app.words(12500000), 'One Crore Twenty Five Lakh');
  assert.equal(app.words(1010), 'One Thousand Ten');
  assert.equal(app.amountWords(150, 'USD'), 'USD One and 50/100 Only');
});
test('delivery is added after tax and blank rows are skipped', () => {
  const r = app.spec.compute({ ...base, discount: '', tax: '0', delivery: '200', items: [{ desc: 'Fan', qty: '1', price: '5000' }, { desc: '', qty: '', price: '' }] });
  assert.equal(r.items[0].value, 'Rs 5,200.00');
  assert.equal(r.items[3].value, 'Rs 0.00');
});
test('long descriptions wrap onto the next line in the printout', () => {
  const r = app.spec.compute({ ...base, items: [{ desc: 'Heavy duty industrial ceiling fan 56 inch with regulator', qty: '1', price: '9000' }] });
  assert.match(r.text, /\n1   Heavy duty industrial +1 +9,000\.00 +9,000\.00\n {4}ceiling fan 56 inch with\n {4}regulator\n/);
});
test('refuses bad input with a friendly message', () => {
  assert.throws(() => app.spec.compute({ ...base, items: [] }), /at least one item/);
  assert.throws(() => app.spec.compute({ ...base, items: [{ desc: 'X', qty: 'two', price: '5' }] }), /valid number for item 1 quantity/);
  assert.throws(() => app.spec.compute({ ...base, items: [{ desc: 'X', qty: '1', price: '5.555' }] }), /at most 2 decimal places/);
  assert.throws(() => app.spec.compute({ ...base, items: [{ desc: '', qty: '1', price: '5' }] }), /enter a description/);
  assert.throws(() => app.spec.compute({ ...base, discount: '120' }), /at most 100/);
  assert.throws(() => app.spec.compute({ ...base, date: '2026-02-30' }), /not a real calendar date/);
  assert.throws(() => app.spec.compute({ ...base, client: '  ' }), /Bill to/);
  assert.throws(() => app.spec.compute({ ...base, items: [{ desc: 'X', qty: '0', price: '5' }] }), /greater than 0/);
});
