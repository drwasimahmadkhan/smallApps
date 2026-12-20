const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, events, TIPS, clock } = require('./logic.js');
const base = {};
for (const i of spec.inputs) base[i.id] = i.value;
const run = o => spec.compute(Object.assign({}, base, o));
let now = 0;
clock.now = () => now;

test('plan by hand: 09:00-17:00, check every 30 min, stand up every 60 = 15 reminders, 7 of them stand-up', () => {
  const r = run({});
  assert.equal(r.items[1].value, '15: 8 posture checks and 7 stand-up breaks');
  assert.equal(r.items[2].value, '09:00 to 17:00 (8 h)');
  assert.deepEqual(r.table.rows.slice(0, 3).map(x => x[0]), ['09:30', '10:00', '10:30']);
  assert.equal(r.table.rows[1][1], 'Stand up, stretch and walk around for 2 to 3 minutes.');
  assert.equal(r.table.rows[2][1], TIPS[1]); // tips take turns
  assert.deepEqual(r.table.rows.at(-1), ['16:30', TIPS[7]]);
});

test('stand-up times that are not on the posture grid, and none at all', () => {
  // every 30, stand up every 45, over 3 h: 30 P, 45 M, 60 P, 90 M, 120 P, 135 M, 150 P
  assert.deepEqual(events(180, 30, 45).map(e => e.t + e.kind[0]), ['30p', '45m', '60p', '90m', '120p', '135m', '150p']);
  assert.equal(run({ move: '0' }).items[1].value, '15: 15 posture checks');
  assert.equal(run({ start: '21:30', end: '01:30', move: '0', every: '60' }).items[2].value, '21:30 to 01:30 next day (4 h)');
});

test('live: countdown, the tip shows for a minute, then the stand-up break', () => {
  now = 0;
  run({ running: true });
  const at = s => { now = s * 1000; return run({ running: true }).items; };
  assert.deepEqual([at(60)[0].label, at(60)[0].value], ['Next reminder in', '29:00']);
  assert.deepEqual([at(1800)[0].label, at(1800)[0].value], ['POSTURE CHECK', TIPS[0]]);
  assert.equal(at(1859)[0].label, 'POSTURE CHECK');
  assert.deepEqual([at(1860)[0].label, at(1860)[0].value, at(1860)[1].value], ['Next reminder in', '29:00 (stand-up break)', TIPS[0]]);
  assert.equal(at(3600)[0].label, 'STAND UP AND MOVE');
  assert.equal(at(3700)[2].value, '2 (1 stand-up)');
  run({ running: false });
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => run({ every: '1' }), /at least 5/);
  assert.throws(() => run({ every: 'often' }), /valid number/);
  assert.throws(() => run({ move: '10' }), /too many/);
  assert.throws(() => run({ move: '-5' }), /at least 0/);
  assert.throws(() => run({ start: '9am' }), /time like 09:00/);
  assert.throws(() => run({ end: '09:00' }), /same time/);
});
