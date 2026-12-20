const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const lines = [
  { item: 'Sales', type: 'revenue', amount: '500,000' }, { item: 'Returns', type: 'returns', amount: '10,000' },
  { item: 'Stock sold', type: 'cogs', amount: '300,000' }, { item: 'Rent', type: 'opex', amount: '40,000' },
  { item: 'Salaries', type: 'opex', amount: '60,000' }, { item: 'Electricity', type: 'opex', amount: '15,000' },
  { item: 'Scrap sale', type: 'otherIncome', amount: '5,000' }, { item: 'Bank charges', type: 'otherExpense', amount: '2,000' }];
const base = { business: 'Rehman Store', period: 'FY 2026', currency: 'Rs', lines, tax: '10' };

test('hand example: net sales 490,000, gross 190,000, operating 75,000, before tax 78,000, net 70,200', () => {
  const r = app.spec.compute(base);
  assert.equal(r.items[0].value, 'Rs 70,200.00 (net margin 14.3%)');
  assert.equal(r.items[1].value, 'Rs 490,000.00');
  assert.equal(r.items[2].value, 'Rs 190,000.00 (gross margin 38.8%)');
  assert.equal(r.items[3].value, 'Rs 115,000.00 (23.5% of sales)');
  assert.equal(r.items[4].value, 'Rs 75,000.00');
  assert.equal(r.items[5].value, 'Rs 7,800.00');
});
test('statement table reads top to bottom with brackets for minus', () => {
  const r = app.spec.compute(base);
  const find = label => r.table.rows.find(row => row[0] === label);
  assert.deepEqual(find('  Less: Returns'), ['  Less: Returns', '(10,000.00)', '']);
  assert.deepEqual(find('Profit before tax'), ['Profit before tax', '78,000.00', '15.9%']);
  assert.deepEqual(r.table.rows[r.table.rows.length - 1], ['NET PROFIT', '70,200.00', '14.3%']);
});
test('a loss pays no tax and shows as a negative bar', () => {
  const r = app.spec.compute({ ...base, lines: [{ item: 'Sales', type: 'revenue', amount: '100000' }, { item: 'Rent', type: 'opex', amount: '130000' }] });
  assert.equal(r.items[0].label, 'Net loss');
  assert.equal(r.items[0].value, 'Rs 30,000.00 (net margin -30.0%)');
  assert.equal(r.items[5].value, 'None (no profit before tax)');
  assert.equal(r.bars[3].value, -30000);
});
test('lines with no name take the type as their name; blank lines are skipped', () => {
  const s = app.statement({ lines: [{ item: '', type: 'revenue', amount: '1000.50' }, { item: '', type: 'opex', amount: '' }], tax: '' });
  assert.equal(s.groups.revenue[0].item, 'Sales / revenue');
  assert.equal(s.net, 100050);
});
test('refuses bad input with a friendly message', () => {
  assert.throws(() => app.spec.compute({ ...base, lines: [] }), /Add your sales/);
  assert.throws(() => app.spec.compute({ ...base, lines: [{ item: 'Rent', type: 'opex', amount: '5' }] }), /Sales \/ revenue line/);
  assert.throws(() => app.spec.compute({ ...base, lines: [{ item: 'Sales', type: 'revenue', amount: '-5' }] }), /at least 0/);
  assert.throws(() => app.spec.compute({ ...base, lines: [{ item: 'Sales', type: 'gift', amount: '5' }] }), /valid type on line 1/);
  assert.throws(() => app.spec.compute({ ...base, lines: [{ item: 'Sales', type: 'revenue', amount: '5' }, { item: 'R', type: 'returns', amount: '6' }] }), /more than the sales/);
  assert.throws(() => app.spec.compute({ ...base, tax: 'ten' }), /valid number/);
});
test('all sales returned: margins show a dash, never NaN or Infinity', () => {
  const r = app.spec.compute({ ...base, tax: '', lines: [{ item: 'Sales', type: 'revenue', amount: '1000' }, { item: 'Back', type: 'returns', amount: '1000' }, { item: 'Rent', type: 'opex', amount: '100' }] });
  assert.equal(r.items[0].value, 'Rs 100.00 (net margin —)');
  assert.ok(!/NaN|Infinity/.test(JSON.stringify(r)));
});
