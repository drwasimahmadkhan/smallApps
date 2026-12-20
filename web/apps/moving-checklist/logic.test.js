const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, whenText, doneSet } = require('./logic.js');
const base = { move: '2027-03-01', today: '2027-02-20', renting: true, kids: false, car: false, pets: false, newCity: false, done: '' };
const run = o => spec.compute(Object.assign({}, base, o));

test('dates by hand: 1 Mar 2027 minus 8 weeks is 4 Jan 2027, plus 30 days is 31 Mar 2027', () => {
  const r = run({});
  assert.deepEqual(r.table.rows[0].slice(0, 3), [1, '8 weeks before', '2027-01-04']);
  assert.deepEqual(r.table.rows[1].slice(0, 3), [2, '7 weeks before', '2027-01-11']);
  assert.deepEqual(r.table.rows.at(-1).slice(0, 3), [30, '30 days after', '2027-03-31']);
  assert.equal(r.items[0].value, 'in 9 days (Monday, 1 March 2027)');
});

test('options choose the tasks; numbers stay fixed', () => {
  assert.equal(run({}).table.rows.length, 24); // 30 minus kids (2), pets (1), car (1), new city (2)
  assert.equal(run({ kids: true, car: true, pets: true, newCity: true }).table.rows.length, 30);
  assert.equal(run({ renting: false }).table.rows.length, 20); // renting adds tasks 3, 21, 24, 30
  const kids = run({ kids: true }).table.rows.map(r => r[0]);
  assert.ok(kids.includes(4) && kids.includes(27) && !kids.includes(12));
});

test('statuses by hand on 20 Feb 2027 with tasks 1-3 and 5 done', () => {
  // Before 20 Feb (more than 9 days before moving day): tasks 1,2,3,5,6,7,8,9,11,14 = 10, 4 of them done.
  const r = run({ done: '1-3, 5' });
  assert.equal(r.items[1].value, '4 of 24 tasks');
  assert.equal(r.items[2].value, '6');
  assert.equal(r.items[3].value, '3'); // 20-26 Feb: tasks 15, 16 (1 week before) and 17 (3 days before)
  assert.match(r.items[4].value, /^#6 Book the movers.*overdue since Monday, 1 February 2027/);
  assert.equal(r.bars[0].display, '17%'); // 4 / 24
  assert.match(r.text, /^\[x\] 1\. 2027-01-04/);
  // after moving day, all done
  assert.equal(run({ today: '2027-04-10', done: '1-30' }).items[4].value, 'Nothing left. Enjoy your new home!');
  assert.equal(run({ today: '2027-03-01' }).items[0].value, 'today (Monday, 1 March 2027)');
});

test('helpers: when labels and done list parsing', () => {
  assert.deepEqual([whenText(-56), whenText(-3), whenText(0), whenText(1), whenText(7)], ['8 weeks before', '3 days before', 'Moving day', '1 day after', '1 week after']);
  assert.deepEqual([...doneSet('2, 4-6 9')], [2, 4, 5, 6, 9]);
  assert.equal(doneSet('').size, 0);
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => run({ move: '2027-02-30' }), /not a real calendar date/);
  assert.throws(() => run({ move: '' }), /valid date for moving day/);
  assert.throws(() => run({ move: '2030-01-01' }), /more than 2 years away/);
  assert.throws(() => run({ move: '2025-01-01' }), /more than a year ago/);
  assert.throws(() => run({ done: '1, two' }), /"two" in the done list is not a task number/);
  assert.throws(() => run({ done: '31' }), /from 1 to 30/);
  assert.throws(() => run({ done: '8-5' }), /runs backwards/);
});
