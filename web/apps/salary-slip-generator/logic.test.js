const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const base = { company: 'Green Valley Foods', employee: 'Ayesha Malik', designation: 'Accounts Officer', empId: 'GVF-014', month: '2026-02',
  earnings: [{ name: 'Basic salary', amount: '60,000' }, { name: 'House rent', amount: '27,000' }, { name: 'Medical', amount: '6,000' }, { name: 'Conveyance', amount: '5,000' }],
  deductions: [{ name: 'Income tax', amount: '1,500' }, { name: 'EOBI', amount: '370' }], unpaid: '2', basis: 'calendar', currency: 'Rs', payMode: '' };

test('hand example: 98,000 gross, 2 of 28 February days unpaid = 7,000; net 98,000 - 1,870 - 7,000 = 89,130', () => {
  const r = app.spec.compute(base);
  assert.equal(r.items[0].value, 'Rs 89,130.00');
  assert.equal(r.items[1].value, 'Rs 98,000.00');
  assert.equal(r.items[2].value, 'Rs 8,870.00');
  assert.equal(r.items[3].value, 'Rs 7,000.00 for 2 day(s) of 28');
  assert.equal(r.items[4].value, 'Rupees Eighty Nine Thousand One Hundred Thirty Only');
});
test('30-day basis: 98,000 x 2 / 30 = 6,533.33', () => {
  const s = app.slip({ ...base, basis: 'thirty' });
  assert.equal(s.unpaid, 653333);
  assert.equal(s.net, 9800000 - 187000 - 653333);
});
test('leap-year February has 29 days and the slip lists both columns', () => {
  const s = app.slip({ ...base, month: '2028-02', unpaid: '0' });
  assert.equal(s.basisDays, 29);
  const text = app.render(s);
  assert.match(text, /SALARY SLIP for February 2028/);
  assert.match(text, /Basic salary +60,000\.00 Income tax +1,500\.00/);
  assert.match(text, /Gross earnings +98,000\.00 Total deductions +1,870\.00/);
});
test('half a day unpaid is allowed and blank lines are skipped', () => {
  const s = app.slip({ ...base, month: '2026-12', unpaid: '0.5', deductions: [{ name: '', amount: '' }], earnings: [{ name: 'Basic', amount: '31000' }] });
  assert.equal(s.unpaid, 50000); // 31,000 / 31 / 2 = 500
  assert.equal(s.net, 3050000);
});
test('refuses bad input with a friendly message', () => {
  assert.throws(() => app.spec.compute({ ...base, month: '2026-13' }), /between 01 and 12/);
  assert.throws(() => app.spec.compute({ ...base, month: 'Dec 2026' }), /YYYY-MM/);
  assert.throws(() => app.spec.compute({ ...base, unpaid: '29' }), /at most 28/);
  assert.throws(() => app.spec.compute({ ...base, unpaid: '1.3' }), /whole or half days/);
  assert.throws(() => app.spec.compute({ ...base, deductions: [{ name: 'Loan', amount: '200000' }] }), /more than the earnings/);
  assert.throws(() => app.spec.compute({ ...base, earnings: [] }), /at least one earning/);
  assert.throws(() => app.spec.compute({ ...base, earnings: [{ name: 'Basic', amount: 'abc' }] }), /valid number/);
  assert.throws(() => app.spec.compute({ ...base, basis: 'x' }), /valid day basis/);
});
