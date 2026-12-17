const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const day = [
  { date: '2026-12-10', time: '06:00', kind: 'breast', minutes: '20' }, { date: '2026-12-10', time: '09:00', kind: 'bottle', amount: '90' },
  { date: '2026-12-10', time: '09:30', kind: 'wet' }, { date: '2026-12-10', time: '12:00', kind: 'bottle', amount: '120' },
  { date: '2026-12-10', time: '13:00', kind: 'sleep', minutes: '90' }, { date: '2026-12-10', time: '14:00', kind: 'dirty' }, { date: '2026-12-10', time: '15:00', kind: 'both' }];
const run = o => app.spec.compute(Object.assign({ rows: day, unit: 'ml', every: '3' }, o));

test('one day by hand: 3 feeds, 210 ml, 20 min nursing, 1 h 30 sleep, 2 wet and 2 dirty', () => {
  const r = run({});
  assert.equal(r.items[0].value, '2026-12-10 12:00 (bottle)');
  assert.equal(r.items[1].value, '15:00');
  assert.equal(r.items[2].value, '3 feeds, 210 ml by bottle, 20 min nursing');
  assert.equal(r.items[3].value, '1 h 30 min');
  assert.equal(r.items[4].value, '2 wet, 2 dirty');
  assert.deepEqual(r.table.rows[0], ['2026-12-10', 3, '210 ml', '20 min', '1 h 30 min', 2, 2]);
});
test('next feed rolls over midnight; rows out of order are sorted', () => {
  const r = run({ rows: [{ date: '2026-12-11', time: '23:00', kind: 'breast', minutes: '15' }, { date: '2026-12-11', time: '08:00', kind: 'bottle', amount: '60' }], every: '2.5' });
  assert.equal(r.items[0].value, '2026-12-11 23:00 (breastfeed)');
  assert.equal(r.items[1].value, '01:30 on 2026-12-12');
});
test('fl oz amounts: 3 + 4 oz = 7.0 fl oz; two days give an average', () => {
  const r = run({ unit: 'oz', rows: [{ date: '2026-12-10', time: '08:00', kind: 'bottle', amount: '3' }, { date: '2026-12-11', time: '08:00', kind: 'bottle', amount: '4' },
    { date: '2026-12-11', time: '11:00', kind: 'bottle', amount: '3' }] });
  assert.equal(r.table.rows[1][2], '7.0 fl oz');
  assert.equal(r.items[5].value, '1.5 feeds, 5.0 fl oz by bottle, 0 h 00 min sleep'); // (3 + 7) / 2 = 5
});
test('refuses missing or unreadable values with friendly messages', () => {
  assert.throws(() => run({ rows: [{ date: '2026-12-10', time: '08:00', kind: 'bottle', amount: 'half' }] }), /valid number for the amount on row 1/);
  assert.throws(() => run({ rows: [{ date: '2026-12-10', time: '08:00', kind: 'bottle', amount: '' }] }), /valid number for the amount on row 1/);
  assert.throws(() => run({ rows: [{ date: '2026-12-10', time: '8am', kind: 'breast', minutes: '10' }] }), /Row 1: enter the time/);
  assert.throws(() => run({ rows: [{ date: '2026-12-10', time: '08:00', kind: 'wet', amount: '50' }] }), /only belongs on a bottle/);
  assert.throws(() => run({ rows: [{ date: '2026-12-10', time: '08:00', kind: 'solid', amount: '30' }] }), /only belongs on a bottle/);
  assert.throws(() => run({ rows: [{ date: '2026-12-10', time: '08:00', kind: 'sleep', minutes: '900' }] }), /at most 720/);
  assert.throws(() => run({ rows: [] }), /at least one entry/);
  assert.throws(() => run({ every: '0' }), /at least 0.5/);
});

test('sleep that runs past midnight counts on the day it started; blank rows are skipped', () => {
  const rows = [{ date: '2026-12-10', time: '22:00', kind: 'sleep', minutes: '300' }, { date: '', time: '', kind: 'breast', minutes: '', amount: '' },
    { date: '2026-12-11', time: '03:00', kind: 'breast', minutes: '25' }];
  const d = app.daily(app.entries(rows, false));
  assert.deepEqual(d.map(x => [x.date, x.sleepMin, x.feeds]), [['2026-12-10', 300, 0], ['2026-12-11', 0, 1]]);
  const r = run({ rows });
  assert.equal(r.items[1].value, '06:00'); // 03:00 + 3 h, same day
  assert.equal(r.items[5].value, '0.5 feeds, 0 ml by bottle, 2 h 30 min sleep'); // 1 feed and 300 min over 2 days
});
