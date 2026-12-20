const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const base = () => {
  const v = {};
  for (const i of app.spec.inputs) v[i.id] = JSON.parse(JSON.stringify(i.value));
  return v;
};

test('electricity by hand: 13,185 - 12,450 = 735 units in 91 days; latest 175 in 30 days', () => {
  const r = app.spec.compute(base());
  assert.equal(r.items[0].value, '735 units in 91 days (8.08 a day)');
  assert.equal(r.items[1].value, '5.83 a day, about 175 units in 30 days, about Rs 9,625');
  assert.equal(r.items[2].label, 'Within your 200-unit limit');
  assert.equal(r.items[2].value, '25 units to spare, or 6.67 a day');
  assert.deepEqual(r.table.rows[1], ['Electricity', '2026-10-01', '2026-11-01', '31', '230', '7.42', '12,650']);
});

test('gas by hand: 4,648 - 4,520 = 128 units in 91 days; latest 58 in 30 days at Rs 60 = 3,480; month total 13,105', () => {
  const r = app.spec.compute(base());
  assert.equal(r.items[3].value, '128 units in 91 days (1.41 a day)');
  assert.equal(r.items[4].value, '1.93 a day, about 58 units in 30 days, about Rs 3,480');
  assert.equal(r.items[5].value, 'Rs 13,105');
  assert.equal(r.bars.length, 3);
});

test('over the limit, readings typed out of order, a lone reading and no prices', () => {
  const r = app.spec.compute({ elecRate: '', gasRate: '', waterRate: '', limit: '200', readings: [
    { date: '2026-02-01', meter: 'electricity', reading: '1300' }, { date: '2026-01-01', meter: 'electricity', reading: '1000' },
    { date: '2026-01-05', meter: 'water', reading: '50' }] });
  // 300 units in 31 days = 9.68 a day -> 290 in 30 days, 90 over 200
  assert.equal(r.items[1].value, '9.68 a day, about 290 units in 30 days');
  assert.equal(r.items[2].label, 'Over your 200-unit limit');
  assert.equal(r.items[2].value, 'by about 90 units; cut to 6.67 units a day');
  assert.equal(r.items[3].value, 'Add a second reading to see units used');
  assert.equal(r.table.rows[0][6], '—');
});

test('refuses readings that go backwards, duplicates and bad input', () => {
  const two = (a, b) => Object.assign(base(), { readings: [{ date: '2026-01-01', meter: 'gas', reading: a }, { date: b.date || '2026-02-01', meter: 'gas', reading: b.r }] });
  assert.throws(() => app.spec.compute(two('500', { r: '400' })), /lower than the one before/);
  assert.throws(() => app.spec.compute(two('500', { r: '600', date: '2026-01-01' })), /two readings on 2026-01-01/);
  assert.throws(() => app.spec.compute(two('500', { r: 'abc' })), /valid number for the reading on row 2/);
  assert.throws(() => app.spec.compute(two('500', { r: '600', date: '2026-13-01' })), /real calendar date/);
  assert.throws(() => app.spec.compute(Object.assign(base(), { elecRate: '-1' })), /at least 0/);
  assert.throws(() => app.spec.compute(Object.assign(base(), { readings: [{ date: '2026-01-01', meter: 'solar', reading: '1' }] })), /Choose a valid meter/);
  assert.throws(() => app.spec.compute(Object.assign(base(), { readings: [] })), /at least two readings/);
});
