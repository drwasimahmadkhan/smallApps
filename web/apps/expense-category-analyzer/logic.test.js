const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');

const defaults = Object.fromEntries(app.spec.inputs.map(i => [i.id, i.value]));
const RULES = defaults.rules;

test('hand-checked sample month: totals per category', () => {
  // Utilities 8,450 + 2,300 = 10,750; Eating out 1,250 + 980 = 2,230; Groceries 12,300; Transport 640 + 410 = 1,050;
  // Fuel 5,000; Subscriptions 1,100; Daraz 3,499 unmatched. Total 35,929; groceries 12,300 / 35,929 = 34.2%
  const r = app.spec.compute(defaults);
  assert.equal(r.items[0].value, '35,929.00');
  assert.equal(r.items[1].value, '10');
  assert.equal(r.items[2].value, 'Groceries: 12,300.00 (34.2%)');
  assert.equal(r.items[3].value, '3,499.00 in 1 transaction');
  assert.deepEqual(r.table.rows[1], ['Utilities', '2', '10,750.00', '29.9%', '5,375.00']);
  assert.equal(r.table.rows.length, 7);
});

test('unquoted thousands in a comma paste, and a category column', () => {
  // "1,250" and "45,000" are split by the commas and joined back; Housing comes from the last column
  const r = app.spec.compute({ data: '2026-11-01, Lunch at cafe, 1,250\n2026-11-02, Rent, 45,000, Housing\nno amount here', rules: RULES, mode: 'all' });
  assert.equal(r.items[0].value, '46,250.00');
  assert.deepEqual(r.table.rows.map(x => [x[0], x[2]]), [['Housing', '45,000.00'], ['Eating out', '1,250.00']]);
  assert.match(r.note, /Skipped 1 line with no amount: line 3\./);
});

test('bank statement: negatives are spending, salary is left out', () => {
  const data = 'Date\tNarration\tAmount\n01/11/2026\tCareem trip\t-1,500\n02/11/2026\tSalary\t50,000\n03/11/2026\tPSO station\t(2,000)';
  const r = app.spec.compute({ data, rules: RULES, mode: 'neg' });
  assert.equal(r.items[0].value, '3,500.00');
  assert.equal(r.items[4].value, '1, totalling 50,000.00');
  assert.deepEqual(r.table.rows.map(x => x[0]), ['Fuel', 'Transport']);
});

test('debit and credit columns: debits always count, credits are left out', () => {
  const data = 'Date,Details,Debit,Credit\n2026-11-01,ATM cash,5000,\n2026-11-02,Salary,,80000\n2026-11-03,Foodpanda,"1,200",';
  const r = app.spec.compute({ data, rules: RULES, mode: 'neg' });
  assert.equal(r.items[0].value, '6,200.00');
  assert.equal(r.items[4].value, '1, totalling 80,000.00');
});

test('amount parsing understands Rs, brackets and DR/CR but not junk', () => {
  assert.equal(app.parseAmount('1,250 DR'), -1250);
  assert.equal(app.parseAmount('(300)'), -300);
  assert.equal(app.parseAmount('Rs. 99.5'), 99.5);
  assert.equal(app.parseAmount('-Rs 1,000'), -1000);
  assert.equal(app.parseAmount('12,50,000'), 1250000);
  assert.ok(Number.isNaN(app.parseAmount('12,34')));
  assert.ok(Number.isNaN(app.parseAmount('0x10')));
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => app.spec.compute({ ...defaults, data: '   ' }), /Paste some transactions/);
  assert.throws(() => app.spec.compute({ ...defaults, rules: 'Foodpanda Eating out' }), /keyword, keyword => Category/);
  assert.throws(() => app.spec.compute({ ...defaults, data: 'just words\nmore words' }), /No line has an amount/);
  assert.throws(() => app.spec.compute({ ...defaults, data: 'Salary, 50000', mode: 'neg' }), /None of the amounts count as spending/);
});
