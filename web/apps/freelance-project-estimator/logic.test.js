const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, quote } = require('./logic.js');
const tasks = [{ task: 'Design', low: '8', high: '12' }, { task: 'Build', low: '20', high: '30' }, { task: 'Testing and fixes', low: '5', high: '' }];
const form = { tasks, rate: '3,000', buffer: '15', expenses: '5,000', fee: '10', deposit: '50' };

test('quote by hand: 40 h x 3,000 = 120,000 + 15% = 138,000 + 5,000 = 143,000; / 0.9 = 158,888.89', () => {
  const q = quote(40, 3000, 15, 5000, 10);
  assert.equal(q.labour, 120000);
  assert.equal(q.net, 143000);
  assert.equal(Math.round(q.gross * 100) / 100, 158888.89);
});

test('defaults: 33 to 47 hours; high = 47 x 3,000 = 141,000 + 21,150 + 5,000 = 167,150 / 0.9 = 185,722.22', () => {
  const r = spec.compute(form);
  assert.equal(r.items[0].value, '185,722.22');
  // low: 33 x 3,000 = 99,000 + 14,850 + 5,000 = 118,850 / 0.9 = 132,055.56
  assert.equal(r.items[1].value, '132,055.56 to 185,722.22');
  assert.equal(r.items[2].value, '33 to 47');
  assert.equal(r.items[3].value, '167,150.00');
  assert.equal(r.items[4].value, '18,572.22');
  assert.equal(r.items[5].value, '92,861.11');
  assert.equal(r.items[6].value, '3,450.00'); // (167,150 - 5,000) / 47
});

test('sure estimates, no fee, no buffer: price is simply hours x rate + expenses', () => {
  const r = spec.compute({ tasks: [{ task: 'Logo', low: '10' }], rate: '2,500', buffer: '', expenses: '', fee: '0', deposit: '' });
  assert.equal(r.items[0].label, 'Price to quote');
  assert.equal(r.items[0].value, '25,000.00');
  assert.equal(r.items[1].value, '10');
  assert.deepEqual(r.table.rows[r.table.rows.length - 1], ['Quote', '10', '25,000.00']);
});

test('refuses bad input with friendly messages', () => {
  assert.throws(() => spec.compute({ ...form, rate: '0' }), /greater than 0/);
  assert.throws(() => spec.compute({ ...form, tasks: [{ task: 'Build', low: 'ten' }] }), /valid number for Build hours/);
  assert.throws(() => spec.compute({ ...form, tasks: [{ task: 'Build', low: '10', high: '5' }] }), /below the low one/);
  assert.throws(() => spec.compute({ ...form, tasks: [{ task: 'Build', low: '0' }] }), /0 hours/);
  assert.throws(() => spec.compute({ ...form, fee: '60' }), /at most 50/);
  assert.throws(() => spec.compute({ ...form, tasks: [] }), /at least one task/);
});
