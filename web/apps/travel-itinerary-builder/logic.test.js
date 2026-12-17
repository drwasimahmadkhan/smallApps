const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const base = () => ({ title: 'Hunza', start: '2027-04-09', days: '4', plans: [] });

test('defaults by hand: 1 Jan 2027 is a Friday, +98 days -> Friday 9 April; 4 days end Monday 12 April, day 3 free', () => {
  const r = app.spec.compute(app.spec.inputs.reduce((o, i) => (o[i.id] = i.value, o), {}));
  assert.equal(r.items[0].value, 'Fri 9 Apr 2027 to Mon 12 Apr 2027');
  assert.equal(r.items[1].value, '4 days, 3 nights');
  assert.equal(r.items[2].value, '6 across 3 days');
  assert.equal(r.items[3].value, 'Day 3');
  assert.match(r.text, /Day 3 · Sunday, 11 April 2027\n  Free day/);
  // the untimed hotel check-in comes after the 13:00 lunch on day 1
  assert.deepEqual(r.table.rows.slice(0, 3).map(x => x[2]), ['06:00', '13:00', 'Any time']);
});

test('plans are sorted by time, am/pm read correctly, and clashes reported', () => {
  const r = app.spec.compute(Object.assign(base(), { days: '2', plans: [
    { day: '1', time: '7:30 pm', what: 'Dinner' }, { day: '1', time: '9 am', what: 'Breakfast' }, { day: '1', time: '19:30', what: 'Call home' },
    { day: '2', time: '12 am', what: 'Night bus' }] }));
  assert.deepEqual(r.table.rows.map(x => [x[0], x[2], x[3]]), [[1, '09:00', 'Breakfast'], [1, '19:30', 'Dinner'], [1, '19:30', 'Call home'], [2, '00:00', 'Night bus']]);
  assert.equal(r.items[4].value, 'Day 1 at 19:30: "Dinner" and "Call home"');
  assert.equal(app.parseTime('12 pm', 't'), 720);
  assert.equal(app.parseTime('12:15 am', 't'), 15);
});

test('crosses month and leap-day ends: 2028-02-27 for 4 days ends 1 March', () => {
  const r = app.spec.compute(Object.assign(base(), { start: '2028-02-27', days: '4' }));
  assert.equal(r.items[0].value, 'Sun 27 Feb 2028 to Wed 1 Mar 2028');
  assert.match(r.text, /Day 3 · Tuesday, 29 February 2028/);
  assert.equal(r.items[3].value, 'Day 1, Day 2, Day 3, Day 4');
  const one = app.spec.compute(Object.assign(base(), { days: '1' }));
  assert.equal(one.items[1].value, '1 day, 0 nights');
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => app.spec.compute(Object.assign(base(), { plans: [{ day: '5', what: 'x' }] })), /only 4 days/);
  assert.throws(() => app.spec.compute(Object.assign(base(), { plans: [{ day: '1', time: '25:00', what: 'x' }] })), /hours must be 00 to 23/);
  assert.throws(() => app.spec.compute(Object.assign(base(), { plans: [{ day: '1', time: '13 pm', what: 'x' }] })), /1 to 12/);
  assert.throws(() => app.spec.compute(Object.assign(base(), { plans: [{ day: '1', time: 'soon', what: 'x' }] })), /like 07:30/);
  assert.throws(() => app.spec.compute(Object.assign(base(), { plans: [{ day: '1.5', what: 'x' }] })), /whole number/);
  assert.throws(() => app.spec.compute(Object.assign(base(), { plans: [{ day: '1', time: '09:00', what: '' }] })), /write what you will do/);
  assert.throws(() => app.spec.compute(Object.assign(base(), { days: '0' })), /at least 1/);
  assert.throws(() => app.spec.compute(Object.assign(base(), { days: '61' })), /at most 60/);
  assert.throws(() => app.spec.compute(Object.assign(base(), { start: '2027-02-30' })), /real calendar date/);
});
