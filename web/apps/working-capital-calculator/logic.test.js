const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, ratios } = require('./logic.js');
const form = { cash: '200,000', receivables: '300,000', inventory: '500,000', otherA: '0', payables: '400,000', shortDebt: '100,000', otherL: '0', sales: '3,650,000', cogs: '2,920,000' };

test('by hand: assets 1,000,000, liabilities 500,000, working capital 500,000, current 2.00, quick 1.00, cash 0.40', () => {
  const r = spec.compute(form);
  assert.equal(r.items[0].value, '500,000.00');
  assert.equal(r.items[1].value, '2.00');
  assert.equal(r.items[2].value, '1.00');
  assert.equal(r.items[3].value, '0.40');
  assert.match(r.note, /comfortable/);
});

test('days: 300,000 / 3,650,000 x 365 = 30, stock 500,000 / 2,920,000 x 365 = 62.5, pay 50, cycle 42.5', () => {
  const rows = spec.compute(form).table.rows;
  assert.equal(rows[0][1], '30.0');
  assert.equal(rows[1][1], '62.5');
  assert.equal(rows[2][1], '50.0');
  assert.equal(rows[3][1], '42.5');
});

test('shortfall, no liabilities and blank optional fields', () => {
  const s = spec.compute({ ...form, payables: '1,200,000' });
  assert.equal(s.items[0].label, 'Working capital shortfall');
  assert.equal(s.items[0].value, '300,000.00');
  assert.equal(s.items[1].value, '0.77'); // 1,000,000 / 1,300,000
  assert.match(s.note, /Below 1/);
  const none = spec.compute({ ...form, payables: '0', shortDebt: '', otherL: '', sales: '', cogs: '' });
  assert.equal(none.items[1].value, '—');
  assert.equal(none.table, undefined);
  assert.equal(ratios({ cash: 0, receivables: 0, inventory: 10, other: 5 }, { payables: 10, shortDebt: 0, other: 0 }).quick, 0);
});

test('refuses bad input with friendly messages', () => {
  assert.throws(() => spec.compute({ ...form, cash: 'plenty' }), /valid number for Cash/);
  assert.throws(() => spec.compute({ ...form, inventory: '-5' }), /at least 0/);
  assert.throws(() => spec.compute({ ...form, cash: '0', receivables: '0', inventory: '0', payables: '0', shortDebt: '0' }), /at least one/);
  assert.throws(() => spec.compute({ ...form, sales: '1e20' }), /at most/);
});
