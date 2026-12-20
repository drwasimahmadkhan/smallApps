const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, readTiers, commission } = require('./logic.js');
const tierRows = [{ from: '0', rate: '2' }, { from: '500,000', rate: '4' }, { from: '1,000,000', rate: '6' }];
const tiers = readTiers(tierRows);
const form = { reps: [{ name: 'Ahmed', sales: '1,200,000', base: '40,000' }, { name: 'Fatima', sales: '450,000', base: '40,000' }], tiers: tierRows, method: 'marginal' };

test('marginal by hand: 1.2m = 500k x 2% + 500k x 4% + 200k x 6% = 10,000 + 20,000 + 12,000 = 42,000', () => {
  assert.equal(commission(1200000, tiers, 'marginal').amount, 42000);
  assert.equal(commission(450000, tiers, 'marginal').amount, 9000);
  assert.equal(commission(500000, tiers, 'marginal').amount, 10000);
});

test('whole amount at the tier reached: 1.2m x 6% = 72,000; exactly 500,000 reaches the 4% tier', () => {
  assert.equal(commission(1200000, tiers, 'whole').amount, 72000);
  assert.equal(commission(500000, tiers, 'whole').amount, 20000);
  assert.equal(commission(499999, tiers, 'whole').amount, 9999.98);
});

test('team result: 51,000 commission on 1,650,000 sales, 3.09% average, pay 131,000', () => {
  const r = spec.compute(form);
  assert.equal(r.items[0].value, '51,000.00');
  assert.equal(r.items[1].value, '1,650,000.00');
  assert.equal(r.items[2].value, '3.09%');
  assert.equal(r.items[3].value, '131,000.00');
  assert.deepEqual(r.table.rows[0], ['Ahmed', '1,200,000.00', '42,000.00', '3.50%', '82,000.00']);
  assert.equal(r.items[4].value, '500,000 × 2% = 10,000.00; 500,000 × 4% = 20,000.00; 200,000 × 6% = 12,000.00');
});

test('tiers that do not start at 0 earn nothing below the first tier; zero sales is fine', () => {
  const t = readTiers([{ from: '100,000', rate: '5' }]);
  assert.equal(commission(80000, t, 'marginal').amount, 0);
  assert.equal(commission(150000, t, 'marginal').amount, 2500);
  const r = spec.compute({ ...form, reps: [{ name: 'New', sales: '0', base: '' }] });
  assert.equal(r.items[0].value, '0.00');
  assert.equal(r.items[2].value, '—');
});

test('refuses bad input with friendly messages', () => {
  assert.throws(() => spec.compute({ ...form, reps: [{ name: 'Ali', sales: 'a lot' }] }), /valid number for Ali's sales/);
  assert.throws(() => spec.compute({ ...form, tiers: [{ from: '500', rate: '2' }, { from: '100', rate: '4' }] }), /lowest to highest/);
  assert.throws(() => spec.compute({ ...form, tiers: [{ from: '0', rate: '120' }] }), /at most 100/);
  assert.throws(() => spec.compute({ ...form, reps: [] }), /at least one salesperson/);
  assert.throws(() => spec.compute({ ...form, method: 'random' }), /way tiers apply/);
});
