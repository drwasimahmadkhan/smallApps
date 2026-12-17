const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const base = () => ({ plants: JSON.parse(JSON.stringify(app.spec.inputs[0].value)), today: '2026-12-17', weather: 'normal', ahead: '14' });

test('defaults on 17 Dec 2026, worked by hand', () => {
  const r = app.spec.compute(base());
  assert.equal(r.items[0].value, 'Snake plant, Aloe vera, Tulsi');
  assert.equal(r.items[1].value, 'Snake plant (6 days), Aloe vera (2 days)');
  assert.equal(r.items[2].value, 'Money plant, Rose (pot): Saturday, 19 December 2026');
  // 14 days 17-30 Dec: snake 1, aloe 1, tulsi 7, rose 4 (19, 22, 25, 28), money 2 (19, 26) = 15
  assert.equal(r.items[3].value, '15');
  assert.deepEqual(r.table.rows[0], ['Snake plant', '21 days', '2026-11-20', '2026-12-11', 'Overdue by 6 days']);
  assert.deepEqual(r.table.rows[2], ['Tulsi', '2 days', '2026-12-15', '2026-12-17', 'Today']);
});

test('the day-by-day plan lists each day once', () => {
  const r = app.spec.compute(base());
  const lines = r.text.split('\n');
  assert.equal(lines.length, 15);
  assert.equal(lines[1], 'Thu 17 Dec  Snake plant, Aloe vera, Tulsi');
  assert.equal(lines[2], 'Fri 18 Dec  -');
  assert.equal(lines[3], 'Sat 19 Dec  Tulsi, Money plant, Rose (pot)');
});

test('a hot spell shortens each interval to about two thirds, never below a day', () => {
  const r = app.spec.compute(Object.assign(base(), { weather: 'hot' }));
  const every = Object.fromEntries(r.table.rows.map(x => [x[0], x[1]]));
  assert.equal(every['Money plant'], '5 days (set 7)');
  assert.equal(every['Tulsi'], '1 day (set 2)');
  assert.equal(every['Snake plant'], '14 days (set 21)');
  const cool = app.spec.compute(Object.assign(base(), { weather: 'cool', ahead: '1' }));
  assert.equal(Object.fromEntries(cool.table.rows.map(x => [x[0], x[1]]))['Rose (pot)'], '5 days (set 3)');
  assert.equal(cool.items[3].label, 'Waterings in the next 1 day');
});

test('refuses future dates, bad intervals and unknown weather with a clear message', () => {
  const one = o => Object.assign(base(), { plants: [Object.assign({ name: 'Fern', every: '3', last: '2026-12-10' }, o)] });
  assert.throws(() => app.spec.compute(one({ last: '2026-12-18' })), /Fern was last watered after today/);
  assert.throws(() => app.spec.compute(one({ every: '0' })), /at least 1/);
  assert.throws(() => app.spec.compute(one({ every: 'weekly' })), /valid number for days between waterings for Fern/);
  assert.throws(() => app.spec.compute(one({ last: '12/10/2026' })), /YYYY-MM-DD/);
  assert.throws(() => app.spec.compute(Object.assign(base(), { weather: 'stormy' })), /Choose a valid weather/);
  assert.throws(() => app.spec.compute(Object.assign(base(), { ahead: '500' })), /at most 90/);
  assert.throws(() => app.spec.compute(Object.assign(base(), { plants: [] })), /at least one plant/);
});
