const test = require('node:test');
const assert = require('node:assert/strict');
const { spec } = require('./logic.js');
const base = {};
for (const i of spec.inputs) base[i.id] = typeof i.value === 'function' ? i.value() : JSON.parse(JSON.stringify(i.value));
base.today = '2026-12-17';
const run = o => spec.compute(Object.assign({}, base, o));
const one = (row, o) => run(Object.assign({ items: [row] }, o));

test('default list on 17 Dec 2026 at 45,000 km, 1,000 km a month, worked by hand', () => {
  // 1,000 km a month = 32.85 km a day.
  // Coolant: 20 Nov 2024 + 24 months = 20 Nov 2026, already past -> overdue (km limit 60,000 is far).
  // Air filter: 34,000 + 10,000 = 44,000 -> 1,000 km over.
  // Brake fluid: 5 Jan 2025 + 24 months = 5 Jan 2027, 19 days away -> due soon.
  // Engine oil: 41,000 + 5,000 = 46,000, 1,000 km left = 30.4 days -> 16 Jan 2027 (before 10 Mar 2027) -> due soon.
  // Spark plugs: 47,000, 2,000 km left = 60.9 days -> 15 Feb 2027 -> OK. Tyres: 48,000, 3,000 km = 91.3 days -> 18 Mar 2027.
  const r = run({});
  assert.deepEqual(r.table.rows.map(x => [x[0], x[3], x[5]]), [
    ['Coolant', '2026-11-20', 'Overdue'],
    ['Air filter', '2026-12-17', 'Overdue'],
    ['Brake fluid', '2027-01-05', 'Due soon'],
    ['Engine oil and oil filter', '2027-01-16 (estimate)', 'Due soon'],
    ['Spark plugs', '2027-02-15 (estimate)', 'OK'],
    ['Tyre rotation and balancing', '2027-03-18 (estimate)', 'OK']]);
  assert.deepEqual(r.table.rows[1].slice(1, 3), ['44,000', '1,000 km over']);
  assert.equal(r.items[0].value, 'Coolant: overdue since Friday, 20 November 2026');
  assert.equal(r.items[1].value, '2');
  assert.equal(r.items[2].value, '2 (within 30 days or 500 km)');
});

test('whichever comes first: km and time both over, and time-only items', () => {
  const r = one({ name: 'Oil', lastKm: '40000', lastDate: '2026-01-01', everyKm: '5000', everyMonths: '6' }, { odo: '45500' });
  assert.equal(r.items[0].value, 'Oil: overdue by 500 km and since Wednesday, 1 July 2026');
  const t = one({ name: 'Battery check', lastKm: '', lastDate: '2026-08-31', everyKm: '', everyMonths: '6' });
  assert.deepEqual(t.table.rows[0], ['Battery check', '—', '—', '2027-02-28', '73', 'OK']); // 31 Aug + 6 months clamps to 28 Feb
});

test('km-only items need km per month for a date; exact limit reads "due now"', () => {
  const r = one({ name: 'Chain', lastKm: '44000', lastDate: '', everyKm: '1000', everyMonths: '' }, { perMonth: '0' });
  assert.deepEqual(r.table.rows[0], ['Chain', '45,000', 'due now', '2026-12-17', '0', 'Overdue']);
  const s = one({ name: 'Chain', lastKm: '44000', lastDate: '', everyKm: '1500', everyMonths: '' }, { perMonth: '0' });
  assert.deepEqual(s.table.rows[0].slice(2), ['500 km', 'set km per month to estimate', '—', 'Due soon']);
  assert.equal(s.items[0].value, 'Chain: in 500 km');
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => run({ odo: 'abc' }), /valid number for the odometer/);
  assert.throws(() => run({ odo: '-1' }), /at least 0/);
  assert.throws(() => run({ today: '2026-13-01' }), /not a real calendar date/);
  assert.throws(() => run({ items: [] }), /at least one service item/);
  assert.throws(() => one({ name: 'Oil', lastKm: '50000', lastDate: '2026-01-01', everyKm: '5000', everyMonths: '' }), /more than the odometer now/);
  assert.throws(() => one({ name: 'Oil', lastKm: '40000', lastDate: '2027-01-01', everyKm: '5000', everyMonths: '6' }), /after today/);
  assert.throws(() => one({ name: 'Oil', lastKm: '40000', lastDate: '', everyKm: '', everyMonths: '' }), /how often it is due/);
  assert.throws(() => one({ name: 'Oil', lastKm: '40000', lastDate: '', everyKm: '5000', everyMonths: '6' }), /date it was last done/);
  assert.throws(() => one({ name: 'Oil', lastKm: '40000', lastDate: '', everyKm: '0', everyMonths: '' }), /greater than 0/);
  assert.throws(() => run({ perMonth: 'lots' }), /valid number for km per month/);
});
