const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const base = { business: 'Khan Properties', number: 'R-5', date: '2026-12-01', from: 'Imran', amount: '1,25,000', currency: 'Rs', method: 'cash', reference: '', purpose: 'security deposit', billTotal: '', paidBefore: '' };

test('amount in lakh grouping and its words', () => {
  const r = app.spec.compute(base);
  assert.equal(r.items[0].value, 'Rs 125,000.00');
  assert.equal(r.items[1].value, 'Rupees One Lakh Twenty Five Thousand Only');
  assert.equal(r.items[2].value, 'No bill total given');
  assert.match(r.text, /Received with thanks from Imran the sum of Rs 125,000\.00/);
});
test('balance: bill 45,000, paid before 20,000, now 25,000 = paid in full; now 20,000.50 leaves 4,999.50', () => {
  const full = app.spec.compute({ ...base, amount: '25000', billTotal: '45000', paidBefore: '20000' });
  assert.equal(full.items[2].value, 'Paid in full');
  const part = app.spec.compute({ ...base, amount: '20000.50', billTotal: '45000', paidBefore: '20000' });
  assert.equal(part.items[2].value, 'Balance due Rs 4,999.50');
  assert.equal(part.items[1].value, 'Rupees Twenty Thousand and Fifty Paisa Only');
  assert.match(part.text, /Balance due: +Rs 4,999\.50/);
});
test('paying more than the bill shows an advance', () => {
  const r = app.spec.compute({ ...base, amount: '50000', billTotal: '45000' });
  assert.equal(r.items[2].value, 'Paid in advance Rs 5,000.00');
});
test('cheque payments carry the cheque number', () => {
  const r = app.spec.compute({ ...base, method: 'cheque', reference: '00123456' });
  assert.equal(r.items[3].value, 'Cheque (00123456)');
  assert.match(r.text, /Paid by: Cheque, ref 00123456/);
});
test('refuses bad input with a friendly message', () => {
  assert.throws(() => app.spec.compute({ ...base, amount: '0' }), /greater than 0/);
  assert.throws(() => app.spec.compute({ ...base, amount: 'forty' }), /valid number for Amount received/);
  assert.throws(() => app.spec.compute({ ...base, method: 'cheque' }), /Enter the cheque number/);
  assert.throws(() => app.spec.compute({ ...base, method: 'barter' }), /valid payment method/);
  assert.throws(() => app.spec.compute({ ...base, paidBefore: '100' }), /total bill too/);
  assert.throws(() => app.spec.compute({ ...base, billTotal: '100', paidBefore: '200' }), /cannot be more than the total bill/);
  assert.throws(() => app.spec.compute({ ...base, from: '' }), /received from/);
});
