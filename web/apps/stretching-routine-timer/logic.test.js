const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, ROUTINES, timeline, clock } = require('./logic.js');
const base = {};
for (const i of spec.inputs) base[i.id] = i.value;
const run = o => spec.compute(Object.assign({}, base, o));
let now = 0;
clock.now = () => now;

test('desk routine by hand: holds 2×20 + 15 + 20 + 20 + 20 + 2×20 + 2×15 = 185 s, 10 holds, 9 switches × 5 s = 45 s, total 3:50', () => {
  const r = run({});
  assert.deepEqual(r.items.slice(1).map(i => i.value), ['3:50', '7 stretches, 10 holds counting both sides', '3:05 (plus 0:45 to switch)']);
  assert.equal(r.table.rows.length, 10);
  assert.deepEqual(r.table.rows[0].slice(0, 3), ['0:00', 'Neck side tilt (left)', '20 s']);
  assert.deepEqual(r.table.rows[1].slice(0, 3), ['0:25', 'Neck side tilt (right)', '20 s']);
  assert.deepEqual(r.table.rows[2].slice(0, 3), ['0:50', 'Chin tuck', '15 s']);
});

test('one hold time for all, no switch time, two rounds', () => {
  // legs: 5 two-sided + 1 = 11 holds × 20 s = 220 s per round; 2 rounds = 440 s = 7:20
  const r = run({ routine: 'legs', hold: '20', gap: '0', rounds: '2' });
  assert.equal(r.items[1].value, '7:20');
  assert.equal(r.table.rows.length, 22);
  assert.equal(r.items[3].value, '7:20 (plus 0:00 to switch)');
  const tl = timeline(ROUTINES.back, null, 10, 1);
  assert.equal(tl.steps.filter(s => s.kind === 'hold').length, 10); // 3 two-sided + 4
  assert.equal(tl.total, 10 * 30 + 9 * 10);
});

test('live timer: holds, switches and the end (test clock)', () => {
  now = 1000;
  run({ running: true });
  const at = s => { now = 1000 + s * 1000; return run({ running: true }).items; };
  assert.deepEqual([at(0)[0].label, at(0)[0].value], ['HOLD · 1 of 10', '0:20  Neck side tilt (left)']);
  assert.equal(at(0)[2].value, 'Neck side tilt (right) (20 s)');
  assert.deepEqual([at(21)[0].label, at(21)[0].value, at(21)[2].value], ['GET INTO POSITION', '0:04  Neck side tilt (right)', 'Hold for 20 s']);
  assert.deepEqual([at(50)[0].label, at(50)[0].value], ['HOLD · 3 of 10', '0:15  Chin tuck']);
  assert.equal(at(229)[2].value, 'Finish');
  assert.equal(at(230)[0].label, 'Routine complete');
  run({ running: false });
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => run({ routine: 'yoga' }), /Choose a valid routine/);
  assert.throws(() => run({ routine: '__proto__' }), /Choose a valid routine/);
  assert.throws(() => run({ hold: '2' }), /at least 5/);
  assert.throws(() => run({ hold: 'half a minute' }), /valid number for the hold time/);
  assert.throws(() => run({ gap: '-1' }), /at least 0/);
  assert.throws(() => run({ rounds: '0' }), /at least 1/);
  assert.throws(() => run({ rounds: '6' }), /at most 5/);
});
