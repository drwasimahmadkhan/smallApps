const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, parseCounts, timeline, clock } = require('./logic.js');
const base = {};
for (const i of spec.inputs) base[i.id] = i.value;
const run = o => spec.compute(Object.assign({}, base, o));
let now = 0;
clock.now = () => now;

test('plans by hand: box 6 breaths = 6 × 16 s = 1:36; 4-7-8 is 19 s, 4 breaths = 1:16', () => {
  const box = run({});
  assert.deepEqual(box.items.slice(1).map(i => i.value), ['breathe in 4 s, hold 4 s, breathe out 4 s, hold 4 s (16 s)', '1:36 for 6 breaths', '3.8']);
  const f = run({ pattern: '478', cycles: '4' });
  assert.deepEqual(f.items.slice(1).map(i => i.value), ['breathe in 4 s, hold 7 s, breathe out 8 s (19 s)', '1:16 for 4 breaths', '3.2']);
  assert.deepEqual(f.table.rows, [['Breathe in', 4], ['Hold', 7], ['Breathe out', 8]]);
  assert.equal(run({ pattern: 'equal', cycles: '1' }).items[3].value, '6'); // 60 / 10 s
});

test('live guide follows the clock (4-7-8, 2 breaths = 38 s)', () => {
  now = 500000;
  run({ pattern: '478', cycles: '2', running: true });
  const at = s => { now = 500000 + s * 1000; return run({ pattern: '478', cycles: '2', running: true }).items; };
  assert.deepEqual([at(0)[0].label, at(0)[0].value], ['BREATHE IN · breath 1 of 2', '0:04']);
  assert.deepEqual([at(4)[0].label, at(4)[0].value, at(4)[1].value], ['HOLD · breath 1 of 2', '0:07', 'Breathe out 8 s']);
  assert.deepEqual([at(11.5)[0].label, at(11.5)[0].value], ['BREATHE OUT · breath 1 of 2', '0:08']); // 7.5 s left rounds up
  assert.equal(at(19)[0].label, 'BREATHE IN · breath 2 of 2');
  assert.equal(at(37)[1].value, 'Finish');
  assert.equal(at(38)[0].label, 'Done');
  run({ running: false });
});

test('own counts: 2, 3 or 4 numbers; zero-second holds are skipped', () => {
  assert.deepEqual(parseCounts('5-5'), [5, 0, 5, 0]);
  assert.deepEqual(parseCounts('4 7 8'), [4, 7, 8, 0]);
  assert.deepEqual(parseCounts('4,4,4,4'), [4, 4, 4, 4]);
  const tl = timeline([4, 0, 6, 0], 2);
  assert.deepEqual(tl.steps.map(s => [s.name, s.start]), [['Breathe in', 0], ['Breathe out', 4], ['Breathe in', 10], ['Breathe out', 14]]);
  assert.equal(tl.total, 20);
  assert.equal(run({ pattern: 'custom', custom: '4-2-6-0', cycles: '5' }).items[2].value, '1:00 for 5 breaths');
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => run({ cycles: '0' }), /at least 1/);
  assert.throws(() => run({ cycles: 'ten' }), /valid number/);
  assert.throws(() => run({ cycles: '2.5' }), /whole number/);
  assert.throws(() => run({ pattern: 'yoga' }), /Choose a valid breathing pattern/);
  assert.throws(() => run({ pattern: 'custom', custom: '4' }), /2 to 4 numbers/);
  assert.throws(() => run({ pattern: 'custom', custom: '0-4-4' }), /at least 1 second/);
  assert.throws(() => run({ pattern: 'custom', custom: '4-30-4' }), /at most 20/);
  assert.throws(() => run({ pattern: 'custom', custom: '20-20-20-20', cycles: '100' }), /over an hour/);
});
