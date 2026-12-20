const test = require('node:test');
const assert = require('node:assert/strict');
const { spec } = require('./logic.js');
const DEF = spec.inputs[0].value;
const run = v => spec.compute(Object.assign({ fills: JSON.parse(JSON.stringify(DEF)), dist: 'km', vol: 'l', cur: 'Rs' }, v));
const item = (r, label) => (r.items.find(i => i.label === label) || {}).value;

test('full-to-full by hand: 360 km on 30 L = 12, then 540 km on 15 + 25 L = 13.5, overall 900 / 70 = 12.86 km/L', () => {
  const r = run({});
  assert.equal(item(r, 'Average'), '12.86 km per litre');
  assert.equal(item(r, 'Litres per 100 km'), '7.78');        // 7000 / 900
  assert.equal(item(r, 'Cost per km'), 'Rs 22.72');          // (8,700 + 4,500 + 7,250) / 900 = 20,450 / 900
  assert.equal(item(r, 'Best / worst stretch'), '13.50 / 12.00 km per litre');
  assert.equal(item(r, 'Total paid (all fill-ups)'), 'Rs 28,850.00');
  assert.equal(item(r, 'Fuel spend per 30 days'), 'Rs 22,722.22 (over 27 days)'); // 20,450 / 27 x 30
  assert.deepEqual(r.table.rows[3], ['2026-11-28', '10,900', '25', 'Rs 290.00', 'yes', '540 km', '13.50']);
});

test('miles and US gallons: 300 miles on 12 gallons = 25 mpg = 9.41 L/100 km', () => {
  const r = run({ dist: 'mi', vol: 'usgal', fills: [
    { date: '2026-01-01', odo: '1000', fuel: '10', amount: '', full: 'yes' },
    { date: '2026-01-08', odo: '1300', fuel: '12', amount: '', full: 'yes' }] });
  assert.equal(item(r, 'Average'), '25.00 mi per US gal');
  assert.equal(item(r, 'Litres per 100 km'), '9.41');        // 235.215 / 25
  assert.equal(item(r, 'Cost per mi'), 'add the amount paid at every fill-up to see this');
});

test('rows may be entered out of order; part fills before the first full tank are ignored', () => {
  const r = run({ fills: [
    { date: '2026-02-10', odo: '5400', fuel: '40', amount: '11000', full: 'yes' },
    { date: '2026-02-01', odo: '5000', fuel: '10', amount: '2800', full: 'no' },
    { date: '2026-02-03', odo: '5100', fuel: '30', amount: '8400', full: 'yes' }] });
  assert.equal(item(r, 'Average'), '7.50 km per litre'); // 300 km / 40 L
  assert.equal(r.table.rows[0][0], '2026-02-01');
});

test('without two full tanks the average says what is missing; blank rows are skipped', () => {
  const r = run({ fills: [
    { date: '2026-03-01', odo: '100', fuel: '10', amount: '2800', full: 'yes' }, { date: '', odo: '', fuel: '', amount: '' },
    { date: '2026-03-05', odo: '300', fuel: '10', amount: '2800', full: 'no' }] });
  assert.match(item(r, 'Average'), /needs two full-tank/);
  assert.equal(item(r, 'Total paid (all fill-ups)'), 'Rs 5,600.00');
});

test('refuses bad rows with a friendly message', () => {
  const f = (over) => run({ fills: [{ date: '2026-01-01', odo: '100', fuel: '10', full: 'yes' }, Object.assign({ date: '2026-01-05', odo: '200', fuel: '10', full: 'yes' }, over)] });
  assert.throws(() => f({ odo: '100' }), /same odometer/);
  assert.throws(() => f({ date: '2025-12-30' }), /earlier date/);
  assert.throws(() => f({ fuel: '0' }), /Row 2 fuel must be greater than 0/);
  assert.throws(() => f({ fuel: 'ten' }), /valid number for Row 2 fuel/);
  assert.throws(() => f({ date: '2026-02-30' }), /not a real calendar date/);
  assert.throws(() => f({ amount: '-5' }), /at least 0/);
  assert.throws(() => run({ fills: [] }), /at least two fill-ups/);
});
