const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const base = o => Object.assign({ log: JSON.parse(JSON.stringify(app.spec.inputs[0].value)), show: '' }, o);

test('defaults by hand: Usman 16,000 due, 8,000 paid; Hina 10,000 + 9,000 due, 15,000 paid', () => {
  const r = app.spec.compute(base());
  assert.deepEqual(r.table.rows[0], ['Sir Usman (Maths)', '2', '30', 'Rs 16,000', 'Rs 8,000', 'Owe Rs 8,000', 'Rs 533']);
  assert.deepEqual(r.table.rows[1], ['Miss Hina (Quran)', '2', '38', 'Rs 19,000', 'Rs 15,000', 'Owe Rs 4,000', 'Rs 500']);
  assert.deepEqual(r.table.rows[2], ['Physics academy', '1', '10', 'Rs 12,000', 'Rs 12,000', 'Paid up', 'Rs 1,200']);
  assert.equal(r.items[0].value, 'Rs 12,000 to Sir Usman (Maths), Miss Hina (Quran)');
});

test('the latest month is shown unless another is chosen', () => {
  const r = app.spec.compute(base());
  assert.equal(r.items[1].label, 'Fees for 2026-12');
  assert.equal(r.items[1].value, 'Rs 29,000');
  assert.equal(r.items[2].value, 'Rs 17,000');
  assert.equal(r.items[3].value, 'Rs 35,000 over 2 months');
  const nov = app.spec.compute(base({ show: '2026-11' }));
  assert.equal(nov.items[1].value, 'Rs 18,000');
  assert.equal(nov.items[2].value, 'Rs 18,000');
});

test('advance payment, half hours and a monthly fee with no class count', () => {
  const r = app.spec.compute({ show: '', log: [
    { month: '2026-01', tutor: 'Coach', basis: 'hour', rate: '1000', classes: '2.5', paid: '3000' },
    { month: '2026-01', tutor: 'Ustad', basis: 'monthly', rate: '5000', classes: '', paid: '5000' }] });
  assert.deepEqual(r.table.rows[0].slice(2, 7), ['2.5', 'Rs 2,500', 'Rs 3,000', 'Rs 500 in advance', 'Rs 1,000']);
  assert.deepEqual(r.table.rows[1].slice(5), ['Paid up', '—']);
  assert.equal(r.items[0].value, 'Rs 0');
  assert.equal(r.items[4].value, 'Rs 500');
});

test('refuses missing class counts, duplicates and bad input with a clear message', () => {
  const one = o => ({ show: '', log: [Object.assign({ month: '2026-01', tutor: 'T', basis: 'class', rate: '500', classes: '4', paid: '0' }, o)] });
  assert.throws(() => app.spec.compute(one({ classes: '' })), /Enter the classes T took in 2026-01/);
  assert.throws(() => app.spec.compute(one({ classes: '3.5' })), /whole number/);
  assert.throws(() => app.spec.compute(one({ rate: 'abc' })), /valid number for the fee for T/);
  assert.throws(() => app.spec.compute(one({ month: '26-01' })), /YYYY-MM/);
  assert.throws(() => app.spec.compute(one({ basis: 'weekly' })), /Choose a valid way T is paid/);
  const dup = one({});
  dup.log.push({ month: '2026-01', tutor: 't', basis: 'class', rate: '500', classes: '1' });
  assert.throws(() => app.spec.compute(dup), /appears twice for 2026-01/);
  assert.throws(() => app.spec.compute({ log: [], show: '' }), /at least one tutor/);
});
