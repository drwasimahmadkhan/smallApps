const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, readOdometers } = require('./logic.js');
const log = JSON.parse(JSON.stringify(spec.inputs[0].value));
const run = v => spec.compute(Object.assign({ log, today: '2026-12-17', odos: 'Car: 46,500', soon: '30' }, v));
const item = (r, label) => (r.items.find(i => i.label === label) || {}).value;

test('due list by hand (today 17 Dec 2026): oil change 1 Aug + 4 months = 1 Dec and 40,000 + 5,000 km, both passed', () => {
  const r = run({});
  assert.deepEqual(r.table.rows[0], ['AC', 'Service', '2026-04-10', '2026-10-10', 'OVERDUE: 68 days late']); // 21 + 30 + 17
  assert.deepEqual(r.table.rows[1], ['Car', 'Oil change', '2026-08-01 at 40,000 km', '2026-12-01 or 45,000 km', 'OVERDUE: 16 days late, 1,500 km over']);
  assert.deepEqual(r.table.rows[2], ['Generator', 'Service', '2026-11-20', '2027-02-20', 'in 65 days']);
  assert.deepEqual(r.table.rows[4], ['Car', 'Tyres', '2025-11-01 at 20,000 km', '60,000 km', '13,500 km to go']);
  assert.equal(r.table.rows.length, 5); // the April oil change is replaced by the August one
  assert.equal(item(r, 'Overdue'), 'AC service, Car oil change');
});

test('spending: all records 78,000; last 12 months leaves out the November 2025 tyres = 30,000', () => {
  const r = run({});
  assert.equal(item(r, 'Spent in all records'), 'Rs 78,000 on 6 jobs');
  assert.equal(item(r, 'Spent in the last 12 months'), 'Rs 30,000');
  assert.match(r.text, /^AC \(Rs 3,500\)/m);
  assert.match(r.text, /Car \(Rs 66,500\)\n {2}2026-08-01 {2}Oil change at 40,000 km — Rs 9,500/);
});

test('due soon by days or by kilometres; unknown odometer is explained', () => {
  const r = run({ today: '2027-01-25', odos: 'Car: 59,000' }); // generator due 20 Feb = 26 days; tyres 1,000 km left < 4,000 (10%)
  assert.equal(item(r, 'Due within 30 days'), 'Generator service, Car tyres');
  const none = run({ odos: '' });
  assert.equal(none.table.rows[1][4], 'OVERDUE: 16 days late, add today\'s odometer to check km');
  assert.equal(readOdometers('car = 1200 km\nBike: 12,000').get('bike'), 12000);
});

test('a one-off job with no repeat only counts in the history', () => {
  const r = run({ log: [{ date: '2026-12-01', item: 'Fridge', work: 'Gas refill', cost: '7,500' }] });
  assert.equal(r.table.rows.length, 0);
  assert.equal(item(r, 'Overdue'), 'nothing');
  assert.equal(item(r, 'Spent in the last 12 months'), 'Rs 7,500');
});

test('refuses bad records with a friendly message', () => {
  const one = o => run({ log: [Object.assign({ date: '2026-12-01', item: 'Car', work: 'Oil', cost: '100', odo: '40000', months: '', km: '' }, o)] });
  assert.throws(() => one({ item: '' }), /name the item/);
  assert.throws(() => one({ date: '2027-01-01' }), /after today/);
  assert.throws(() => one({ km: '5000', odo: '' }), /needs the odometer reading/);
  assert.throws(() => one({ km: '5000', odo: '50000' }), /lower than the reading logged/);
  assert.throws(() => one({ months: '1.5' }), /whole number/);
  assert.throws(() => one({ cost: 'free' }), /valid number for Row 1 cost/);
  assert.throws(() => run({ odos: 'Car 46500' }), /should look like/);
  assert.throws(() => run({ log: [] }), /at least one service record/);
});
