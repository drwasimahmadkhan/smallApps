const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, create, start, pause, lap, show, lapTable, clock, resetForTest } = require('./logic.js');
let now = 0;
clock.now = () => now;
let state = { running: false, lap: false, clear: false, target: '' };
const at = (ms, change) => { now = ms; state = Object.assign(state, change || {}); return spec.compute(Object.assign({}, state)); };
const item = (r, label) => (r.items.find(i => i.label === label) || {}).value;

test('formatting by hand: hundredths, minutes and hours', () => {
  assert.equal(show(0), '0:00.00');
  assert.equal(show(6245), '1:02.45');
  assert.equal(show(360000 + 6100 + 7), '1:01:01.07');
  assert.deepEqual(lapTable([6245, 12400]).map(r => r.lap), [6245, 6155]); // 124.00 − 62.45 = 61.55 s
});

test('start, laps, pause and resume with a test clock', () => {
  resetForTest(); state = { running: false, lap: false, clear: false, target: '' };
  assert.equal(at(0).items[0].value, '0:00.00');
  at(1000, { running: true });
  assert.equal(at(63450, { lap: true }).table.rows[0][1], '1:02.45'); // 62.45 s after starting
  const r = at(125000, { lap: false }); // second lap at 124.00 s
  assert.deepEqual(r.table.rows, [[2, '1:01.55', '2:04.00', 'fastest'], [1, '1:02.45', '1:02.45', 'slowest']]);
  assert.equal(item(r, 'Average lap'), '1:02.00'); // 124.00 / 2
  assert.equal(at(130000, { running: false }).items[0].value, '2:09.00');
  assert.equal(at(200000).items[0].value, '2:09.00'); // paused time does not count
  assert.equal(at(200500, { lap: true }).table.rows.length, 2); // a lap press while paused is ignored
  at(210000, { running: true });
  const r2 = at(211000);
  assert.deepEqual([r2.items[0].label, r2.items[0].value], ['Running', '2:10.00']);
  const c = at(212000, { clear: true });
  assert.equal(c.items[0].value, '0:00.00');
  assert.equal(item(c, 'Laps'), '0');
  assert.equal(at(213000).items[0].value, '0:01.00'); // still running after the reset
});

test('target lap time flags slow laps', () => {
  resetForTest(); state = { running: false, lap: false, clear: false, target: '62' };
  at(0); at(0, { running: true }); at(62450, { lap: true }); const r = at(124000, { lap: false });
  assert.equal(item(r, 'Laps over the target of 1:02.00'), '1');
  assert.equal(r.table.rows[1][3], 'slowest, +0:00.45 over target');
  assert.match(r.text, /^Lap,Lap time,Total\n1,1:02.45,1:02.45\n2,1:01.55,2:04.00$/);
});

test('pure stopwatch: pausing twice or lapping when stopped changes nothing', () => {
  const s = create();
  lap(s, 500); start(s, 1000); start(s, 2000); pause(s, 3000); pause(s, 4000);
  assert.deepEqual([s.base, s.laps.length, s.running], [2000, 0, false]);
});

test('refuses a bad target lap time with a friendly message', () => {
  resetForTest();
  assert.throws(() => spec.compute({ running: false, lap: false, clear: false, target: 'fast' }), /valid number/);
  assert.throws(() => spec.compute({ running: false, lap: false, clear: false, target: '0' }), /at least 0.01/);
  assert.throws(() => spec.compute({ running: false, lap: false, clear: false, target: '1e9' }), /at most 86400/);
});
