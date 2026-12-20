const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');

const bills = app.spec.inputs[0].value;
const base = { bills, month: '2026-12', remind: '3', weekStart: 'mon' };

test('hand-checked December 2026: four monthly bills, 29,000 in total', () => {
  // 8,000 + 2,500 + 3,500 + 15,000 = 29,000; water is Jan/Apr/Jul/Oct, insurance is March
  const r = app.spec.compute(base);
  assert.equal(r.items[0].value, '29,000.00');
  assert.equal(r.items[1].value, '4');
  // set aside: 29,000 + 1,800/3 + 45,000/12 = 29,000 + 600 + 3,750 = 33,350
  assert.equal(r.items[2].value, '33,350.00');
  assert.equal(r.items[3].value, 'School fee: 15,000.00 on 10 December');
  // 1 Dec 2026 is a Tuesday, so the 5th is a Saturday; reminder 3 days before
  assert.deepEqual(r.table.rows[0], ['2026-12-05', 'Saturday', 'PTCL internet', '3,500.00', 'Monthly', '2026-12-02']);
  assert.deepEqual(r.table.rows.map(x => x[2]), ['PTCL internet', 'K-Electric', 'School fee', 'Sui gas']);
});

test('quarterly and yearly bills land only in their months', () => {
  const oct = app.spec.compute({ ...base, month: '2026-10' });
  assert.equal(oct.items[0].value, '30,800.00');
  const mar = app.spec.compute({ ...base, month: '2027-03' });
  assert.ok(mar.table.rows.some(x => x[2] === 'Car insurance' && x[0] === '2027-03-01'));
  const before = app.spec.compute({ ...base, month: '2025-12' });
  assert.equal(before.items[1].value, '0');
  assert.equal(before.table, undefined);
});

test('a bill due on the 31st falls on the 28th in February and back on the 31st in March', () => {
  const b = { name: 'Rent', amount: 50000, first: new Date(Date.UTC(2026, 0, 31)), every: 1 };
  assert.equal(app.dueIn(b, 2026, 1).toISOString().slice(0, 10), '2026-02-28');
  assert.equal(app.dueIn(b, 2026, 2).toISOString().slice(0, 10), '2026-03-31');
  assert.equal(app.dueIn(b, 2028, 1).toISOString().slice(0, 10), '2028-02-29');
  assert.equal(app.dueIn({ ...b, every: 0 }, 2026, 1), null);
});

test('calendar grid: February 2026 starts on a Sunday', () => {
  const lines = app.calendar(2026, 1, { 28: '*' }, true).split('\n');
  assert.equal(lines[0], 'February 2026');
  assert.equal(lines[1], ' Mon Tue Wed Thu Fri Sat Sun');
  assert.equal(lines[2], ' '.repeat(26) + '1');
  assert.equal(lines[3], '  2   3   4   5   6   7   8');
  assert.equal(lines[lines.length - 1], ' 23  24  25  26  27  28*');
  // Sunday-first: the 1st is in the first column
  assert.equal(app.calendar(2026, 1, {}, false).split('\n')[2], '  1   2   3   4   5   6   7');
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => app.spec.compute({ ...base, month: 'December' }), /YYYY-MM/);
  assert.throws(() => app.spec.compute({ ...base, month: '2026-13' }), /YYYY-MM/);
  assert.throws(() => app.spec.compute({ ...base, bills: [{ name: 'Gas', amount: 'abc', first: '2026-01-01', every: '1' }] }), /valid number for Gas amount/);
  assert.throws(() => app.spec.compute({ ...base, bills: [{ name: 'Gas', amount: '100', first: '2026-02-30', every: '1' }] }), /not a real calendar date/);
  assert.throws(() => app.spec.compute({ ...base, bills: [] }), /at least one bill/);
  assert.throws(() => app.spec.compute({ ...base, remind: '-1' }), /at least 0/);
});
