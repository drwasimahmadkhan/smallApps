const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const bk = (name, people, time, table) => ({ name, phone: '', people: String(people), time, table: table || '', note: '' });
const bookings = [bk('Ali', 4, '7:00 pm'), bk('Sara', 2, '19:30'), bk('Bilal', 4, '8:00 pm'), bk('Khan family', 6, '8 pm'), bk('Hina', 3, '8:15 pm'), bk('Omar', 2, '9:00 pm')];
const base = { date: '2026-12-19', tables: 'T1: 2, T2: 4, T3: 4\nT4: 6', sitting: '90', clock: 'h12', bookings };
const run = o => app.spec.compute(Object.assign({}, base, o));

test('seating by hand: smallest free table that fits, one 90-minute sitting each', () => {
  const r = run({});
  // Ali 7:00 T2; Sara 7:30 T1; at 8:00 the bigger party first: Khan T4, Bilal T3;
  // Hina 8:15 needs 3+ seats but T2 is held until 8:30; Omar 9:00 gets T1 the moment Sara's sitting ends
  assert.deepEqual(r.table.rows.map(x => [x[0], x[2], x[4], x[6]]), [
    ['7:00 pm', 'Ali', 'T2', 'Seated'], ['7:30 pm', 'Sara', 'T1', 'Seated'], ['8:00 pm', 'Khan family', 'T4', 'Seated'],
    ['8:00 pm', 'Bilal', 'T3', 'Seated'], ['8:15 pm', 'Hina', '—', 'Waiting list: no table that size free'], ['9:00 pm', 'Omar', 'T1', 'Seated']]);
});
test('totals by hand: 21 people booked, 18 seated, 16 of 16 seats in use at 8:00 pm', () => {
  const r = run({});
  assert.equal(r.items[0].value, '6 (21 people) on Saturday, 19 December 2026');
  assert.equal(r.items[1].value, '5 bookings, 18 people');
  assert.equal(r.items[2].value, 'Hina (3, 8:15 pm)');
  assert.equal(r.items[3].value, '8:00 pm: 16 of 16 seats in use');
});
test('a chosen table is kept first; clashes and small tables are flagged', () => {
  const r = run({ bookings: [bk('Ali', 4, '19:00'), bk('Zara', 2, '19:15', 't2')] });
  assert.deepEqual(r.table.rows.map(x => [x[2], x[4]]), [['Ali', 'T3'], ['Zara', 'T2']]);
  const c = run({ bookings: [bk('X', 2, '19:00', 'T1'), bk('Y', 2, '20:00', 'T1'), bk('Z', 5, '19:00', 'T2')] });
  // at the same time the bigger party is listed first
  assert.deepEqual(c.table.rows.map(x => [x[2], x[6]]), [['Z', 'Seated, but T2 has only 4 seats'], ['X', 'Seated'], ['Y', 'Clash: T1 is booked for X']]);
  // joined tables: T3+T4 seat 4 + 6 = 10, and an auto booking cannot then take T3
  const joined = run({ bookings: [bk('Party', 9, '20:00', 'T3 + t4'), bk('Pair', 4, '20:30')] });
  assert.deepEqual(joined.table.rows.map(x => [x[2], x[4], x[6]]), [['Party', 'T3+T4', 'Seated'], ['Pair', 'T2', 'Seated']]);
  assert.equal(run({ bookings: [bk('A', 2, '20:00', 'T3'), bk('B', 8, '20:30', 'T3+T4')] }).table.rows[1][6], 'Clash: T3 is booked for A');
  assert.throws(() => run({ bookings: [bk('A', 2, '20:00', 'T3+T3')] }), /joined tables like T3\+T4/);
  const big = run({ bookings: [bk('Wedding', 30, '20:00')] });
  assert.equal(big.table.rows[0][6], 'Waiting list: no table seats 30');
  assert.equal(run({ clock: 'h24' }).table.rows[0][1], '20:30');
});
test('times read the same in 12- and 24-hour forms', () => {
  assert.equal(app.parseTime('8:30 pm', 't'), 1230);
  assert.equal(app.parseTime('20:30', 't'), 1230);
  assert.equal(app.parseTime('12:15 am', 't'), 15);
  assert.equal(app.clock(1230 + 90 + 120, 'h12'), '12:00 am');
});
test('refuses bad tables, people, times and unknown tables with a friendly message', () => {
  assert.throws(() => run({ tables: 'T1 4' }), /name: seats/);
  assert.throws(() => run({ tables: 'T1: 0' }), /at least 1/);
  assert.throws(() => run({ tables: 'T1: 2, t1: 4' }), /listed twice/);
  assert.throws(() => run({ tables: '' }), /List your tables/);
  assert.throws(() => run({ bookings: [bk('Ali', 'four', '19:00')] }), /valid number for the number of people for Ali/);
  assert.throws(() => run({ bookings: [bk('Ali', 2.5, '19:00')] }), /whole number/);
  assert.throws(() => run({ bookings: [bk('Ali', 2, '25:00')] }), /0 to 23/);
  assert.throws(() => run({ bookings: [bk('Ali', 2, '')] }), /what time/);
  assert.throws(() => run({ bookings: [bk('Ali', 2, '19:00', 'T9')] }), /no table called "T9"/);
  assert.throws(() => run({ bookings: [{ name: 'Ali', phone: 'call me', people: '2', time: '19:00' }] }), /phone number/);
  assert.throws(() => run({ bookings: [] }), /at least one booking/);
  assert.throws(() => run({ sitting: '5' }), /at least 15/);
  assert.throws(() => run({ date: '2026-13-01' }), /not a real calendar date|valid date/);
});
