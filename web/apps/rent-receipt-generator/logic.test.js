const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const base = o => Object.assign({ tenant: 'Bilal Ahmed', landlord: 'Tariq Mehmood', address: 'House 12, Street 4, G-11/2, Islamabad', rent: '45000', first: '2026-01', months: '1', day: '5', mode: 'cash', startNo: '1' }, o);

test('amount in words uses lakh and crore', () => {
  assert.equal(app.words(45000), 'Forty-Five Thousand');
  assert.equal(app.words(125000), 'One Lakh Twenty-Five Thousand');
  assert.equal(app.words(1234567), 'Twelve Lakh Thirty-Four Thousand Five Hundred Sixty-Seven');
  assert.equal(app.words(30000000), 'Three Crore');
  assert.equal(app.words(100100), 'One Lakh One Hundred');
  assert.equal(app.amountWords(18500.5), 'Rupees Eighteen Thousand Five Hundred and Fifty Paisa Only');
});

test('one receipt reads correctly', () => {
  const r = app.spec.compute(base());
  const lines = r.text.split('\n');
  assert.equal(lines[1], 'Date: 5 January 2026');
  assert.equal(lines[3], 'Received from Bilal Ahmed the sum of Rs 45,000');
  assert.equal(lines[4], '(Rupees Forty-Five Thousand Only) in cash');
  assert.equal(lines[5], 'as rent for the month of January 2026');
  assert.equal(r.items[3].value, 'Rs 45,000');
  assert.equal(app.spec.compute(base({ address: 'Flat 3, Clifton.' })).text.split('\n')[6], 'for the property at Flat 3, Clifton.');
});

test('three months from November 2026 cross into the new year, day 31 moves to month end', () => {
  const r = app.spec.compute(base({ first: '2026-11', months: '3', day: '31', startNo: '41', mode: 'bank' }));
  assert.deepEqual(r.table.rows, [['41', 'November 2026', '2026-11-30', '45,000.00'], ['42', 'December 2026', '2026-12-31', '45,000.00'], ['43', 'January 2027', '2027-01-31', '45,000.00']]);
  assert.equal(r.items[0].value, '3 (No. 41 to 43)');
  assert.equal(r.items[1].value, 'November 2026 to January 2027');
  assert.equal(r.items[3].value, 'Rs 135,000');
  assert.match(r.note, /1 receipt is dated the last day/);
  assert.equal(r.text.split('-'.repeat(64)).length, 3);
  assert.match(r.text, /by bank transfer/);
});

test('refuses missing names, bad rent, bad months and unknown payment methods', () => {
  assert.throws(() => app.spec.compute(base({ tenant: '  ' })), /Enter the tenant name/);
  assert.throws(() => app.spec.compute(base({ rent: '0' })), /greater than 0/);
  assert.throws(() => app.spec.compute(base({ rent: '45,000.555' })), /2 decimal places/);
  assert.throws(() => app.spec.compute(base({ rent: 'forty' })), /valid number for the monthly rent/);
  assert.throws(() => app.spec.compute(base({ first: '2026-13' })), /YYYY-MM/);
  assert.throws(() => app.spec.compute(base({ months: '25' })), /at most 24/);
  assert.throws(() => app.spec.compute(base({ day: '0' })), /at least 1/);
  assert.throws(() => app.spec.compute(base({ mode: 'gold' })), /Choose a valid payment method/);
});
