const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, lineAmount } = require('./logic.js');
const lines = [
  { name: 'Sales', type: 'in', amount: '300,000', every: 'monthly', from: '1', growth: '0' },
  { name: 'Rent', type: 'out', amount: '50,000', every: 'monthly', from: '1', growth: '0' },
  { name: 'Salaries', type: 'out', amount: '200,000', every: 'monthly', from: '1', growth: '0' },
  { name: 'Advance tax', type: 'out', amount: '60,000', every: 'quarterly', from: '3', growth: '0' },
  { name: 'New equipment', type: 'out', amount: '150,000', every: 'once', from: '2', growth: '0' }
];
const form = { opening: '100,000', start: '2027-01-01', lines };

test('months by hand: Jan +50,000 = 150,000; Feb -100,000 = 50,000; Mar -10,000 = 40,000 (the lowest)', () => {
  const r = spec.compute(form);
  assert.deepEqual(r.table.rows[0], ['Jan 2027', '300,000.00', '250,000.00', '50,000.00', '150,000.00']);
  assert.deepEqual(r.table.rows[1], ['Feb 2027', '300,000.00', '400,000.00', '-100,000.00', '50,000.00']);
  assert.deepEqual(r.table.rows[2], ['Mar 2027', '300,000.00', '310,000.00', '-10,000.00', '40,000.00']);
  assert.equal(r.items[4].value, '40,000.00 in Mar 2027');
});

test('year totals: in 3,600,000; out 3,000,000 + 150,000 + 4 x 60,000 = 3,390,000; end 310,000', () => {
  const r = spec.compute(form);
  assert.equal(r.items[0].value, '310,000.00');
  assert.equal(r.items[1].value, '3,600,000.00');
  assert.equal(r.items[2].value, '3,390,000.00');
  assert.equal(r.items[3].value, '+210,000.00');
  assert.equal(r.items[5].value, 'never in these 12 months');
});

test('frequency, start month and growth for one line', () => {
  const q = { amount: 60000, every: 'quarterly', start: 3, growth: 0 };
  assert.deepEqual([1, 2, 3, 4, 6, 9, 12].map(m => lineAmount(q, m)), [0, 0, 60000, 0, 60000, 60000, 60000]);
  const g = { amount: 100000, every: 'monthly', start: 2, growth: 10 };
  assert.equal(lineAmount(g, 1), 0);
  assert.equal(lineAmount(g, 2), 100000);
  assert.equal(Math.round(lineAmount(g, 4)), 121000);
  assert.equal(lineAmount({ amount: 5, every: 'yearly', start: 6, growth: 0 }, 6), 5);
});

test('warns the first month cash runs out; labels cross into the next year', () => {
  const r = spec.compute({ ...form, opening: '0', start: '2027-11-15' });
  // Nov: +50,000; Dec: -100,000 -> -50,000
  assert.equal(r.items[5].value, 'in Dec 2027 (short by 50,000.00)');
  assert.equal(r.table.rows[2][0], 'Jan 2028');
});

test('refuses bad input with friendly messages', () => {
  assert.throws(() => spec.compute({ ...form, opening: 'some' }), /valid number for Cash at the start/);
  assert.throws(() => spec.compute({ ...form, lines: [{ name: 'Rent', type: 'out', amount: '5', every: 'monthly', from: '13' }] }), /at most 12/);
  assert.throws(() => spec.compute({ ...form, lines: [{ name: 'Rent', type: 'sideways', amount: '5' }] }), /in or out/);
  assert.throws(() => spec.compute({ ...form, lines: [{ name: 'Rent', type: 'out', amount: '5', every: 'weekly' }] }), /how often/);
  assert.throws(() => spec.compute({ ...form, start: '2027-13-01' }), /not a real calendar date/);
  assert.throws(() => spec.compute({ ...form, lines: [] }), /at least one line/);
});
