const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, plan, stateAt, clock } = require('./logic.js');
const base = {};
for (const i of spec.inputs) base[i.id] = i.value;
const run = o => spec.compute(Object.assign({}, base, o));
let now = 0;
clock.now = () => now;

test('workday plan by hand: 09:00 to 17:00 every 20 min = 23 breaks (09:20 ... 16:40), 23 × 20 s = 7:40', () => {
  const r = run({});
  assert.equal(r.items[1].value, '23 (09:00 to 17:00, every 20 min)');
  assert.equal(r.items[2].value, '7:40');
  assert.deepEqual(r.table.rows[0], [1, '09:20', '20 s']);
  assert.deepEqual(r.table.rows.at(-1), [23, '16:40', '20 s']);
});

test('night shift passes midnight: 22:00 to 06:00 every 30 min = 15 breaks', () => {
  const p = plan(22 * 60, 6 * 60, 30);
  assert.equal(p.times.length, 15); // 8 h = 16 slots, the one at 06:00 is the end of the shift
  const r = run({ start: '22:00', end: '06:00', every: '30' });
  assert.equal(r.items[1].value, '15 (22:00 to 06:00 next day, every 30 min)');
  assert.deepEqual(r.table.rows.slice(3, 5).map(x => x[1]), ['00:00', '00:30']);
});

test('live: 20 minutes of work, then a 20-second break, then the cycle repeats', () => {
  assert.deepEqual(stateAt(0, 1200, 20), { phase: 'work', left: 1200, breaks: 0 });
  assert.deepEqual(stateAt(1200, 1200, 20), { phase: 'break', left: 20, breaks: 0 });
  assert.deepEqual(stateAt(1220, 1200, 20), { phase: 'work', left: 1200, breaks: 1 });
  now = 10000;
  run({ running: true });
  const at = s => { now = 10000 + s * 1000; return run({ running: true }).items; };
  assert.deepEqual([at(60)[0].label, at(60)[0].value], ['Next eye break in', '19:00']);
  assert.deepEqual([at(1205)[0].label, at(1205)[0].value.slice(0, 4)], ['LOOK AWAY NOW', '0:15']);
  assert.equal(at(2445)[1].value, '2'); // 2 × 1220 s = 2440 s, two breaks done
  run({ running: false });
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => run({ every: '2' }), /at least 5/);
  assert.throws(() => run({ every: 'twenty' }), /valid number/);
  assert.throws(() => run({ breakSec: '5' }), /at least 10/);
  assert.throws(() => run({ start: '25:00' }), /time like 09:00/);
  assert.throws(() => run({ end: '' }), /time like 09:00/);
  assert.throws(() => run({ end: '09:00' }), /are the same time/);
});
