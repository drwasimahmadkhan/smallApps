const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, parseHours, debt } = require('./logic.js');
const week = [['Mon', '6'], ['Tue', '6.5'], ['Wed', '7'], ['Thu', '5:30'], ['Fri', '7'], ['Sat', '9'], ['Sun', '8.5']].map(([day, slept]) => ({ day, slept }));
const run = o => spec.compute(Object.assign({ need: '8', nights: week, days: '7' }, o));

test('a week: slept 6 + 6.5 + 7 + 5.5 + 7 + 9 + 8.5 = 49.5 h of 56 h needed, so 6.5 h of debt', () => {
  const r = run({});
  assert.equal(r.items[0].value, '6 h 30 min');
  assert.equal(r.items[1].value, '49 h 30 min over 7 nights');
  assert.equal(r.items[2].value, '56 h 00 min');
  assert.equal(r.items[3].value, '7 h 04 min'); // 2,970 min / 7 = 424.3 min
  assert.equal(r.items[4].value, '5 of 7');
});
test('catch-up: 390 min over 7 days = 55.7, about 56 min extra a night (8 h 56 min in all)', () => {
  const r = run({});
  assert.equal(r.items[5].value, 'sleep 0 h 56 min extra a night (8 h 56 min in all)');
  const two = run({ days: '2' });
  assert.equal(two.items[5].value, 'sleep 3 h 15 min extra a night (11 h 15 min in all)');
  assert.match(two.note, /more than 2 hours extra/);
});
test('running debt night by night: 2 + 1.5 + 1 + 2.5 = 7 h by Thursday, 8 h by Friday, then Saturday and Sunday pay back to 6.5 h', () => {
  const r = run({});
  assert.deepEqual(r.table.rows[0], ['Mon', '6 h 00 min', '−2 h 00 min', '2 h 00 min']);
  assert.deepEqual(r.table.rows[3], ['Thu', '5 h 30 min', '−2 h 30 min', '7 h 00 min']);
  assert.deepEqual(r.table.rows[5], ['Sat', '9 h 00 min', '+1 h 00 min', '7 h 00 min']);
  assert.deepEqual(r.table.rows[6].slice(3), ['6 h 30 min']);
  assert.equal(r.bars.length, 7);
});
test('hour formats and blank nights; more sleep than needed means no debt', () => {
  assert.equal(parseHours('6:30', 'x'), 390);
  assert.equal(parseHours('6h 30m', 'x'), 390);
  assert.equal(parseHours('7.25', 'x'), 435);
  assert.equal(parseHours('', 'x'), null);
  const r = run({ need: '7', nights: [{ day: 'Mon', slept: '8' }, { day: 'Tue', slept: '' }, { day: 'Wed', slept: '7:30' }] });
  assert.equal(r.items[0].value, 'None: 1 h 30 min more than you need');
  assert.equal(r.items[1].value, '15 h 30 min over 2 nights');
  assert.equal(r.items.length, 5);
  assert.deepEqual(debt([{ name: 'a', slept: 0 }], 480).debt, 480);
});
test('refuses text, impossible hours and minutes, an odd need, no nights and bad catch-up days', () => {
  assert.throws(() => run({ nights: [{ day: 'Mon', slept: 'lots' }] }), /Mon: enter hours like 7/);
  assert.throws(() => run({ nights: [{ day: 'Mon', slept: '25' }] }), /more than 24 hours/);
  assert.throws(() => run({ nights: [{ day: 'Mon', slept: '6:75' }] }), /at most 59/);
  assert.throws(() => run({ need: '2' }), /between 4 and 12 hours/);
  assert.throws(() => run({ need: '' }), /hours of sleep you need/);
  assert.throws(() => run({ nights: [{ day: 'Mon', slept: '' }] }), /at least one night/);
  assert.throws(() => run({ days: '0' }), /at least 1/);
  assert.throws(() => run({ days: '1.5' }), /whole number/);
});
