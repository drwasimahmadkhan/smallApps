const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, timeline, phaseAt, clock } = require('./logic.js');
const base = {};
for (const i of spec.inputs) base[i.id] = i.value;
const run = o => spec.compute(Object.assign({}, base, o));
let now = 0;
clock.now = () => now;

test('defaults by hand: 10 s get ready + 8 × 40 s work + 7 × 20 s rest (none after the last round) = 470 s = 7:50', () => {
  const r = run({});
  assert.deepEqual(r.items.slice(1).map(i => i.value), ['7:50', '5:20 (8 intervals of 40 s)', '2:20']);
  assert.equal(r.table.rows.length, 16); // 1 + 8 + 7
  assert.deepEqual(r.table.rows[3], [4, 'Squats', '2/8', '1:10', '40 s']);
  assert.deepEqual(r.table.rows.at(-1), [16, 'Mountain climbers', '8/8', '7:10', '40 s']); // exercises rotate: round 8 is the 4th again
});

test('sets add a longer rest between them: 2 sets = 10 + 2 × 460 + 60 = 990 s = 16:30; cool-down goes at the end', () => {
  assert.equal(run({ sets: '2' }).items[1].value, '16:30');
  const tl = timeline({ work: 30, rest: 0, rounds: 2, sets: 2, setRest: 45, prep: 0, cool: 120, exercises: [] });
  assert.deepEqual(tl.map(x => [x.kind, x.start, x.dur]), [['work', 0, 30], ['work', 30, 30], ['setrest', 60, 45], ['work', 105, 30], ['work', 135, 30], ['cool', 165, 120]]);
});

test('live timer: where the workout is at each moment (test clock)', () => {
  now = 1000000;
  run({ running: true });
  const at = s => { now = 1000000 + s * 1000; return run({ running: true }).items; };
  assert.deepEqual([at(9.5)[0].label, at(9.5)[0].value], ['GET READY', '0:01']);
  assert.deepEqual([at(10)[0].label, at(10)[0].value, at(10)[1].value], ['WORK · round 1 of 8', '0:40  Jumping jacks', 'Rest (20 s)']);
  assert.deepEqual([at(55)[0].label, at(55)[0].value], ['REST · round 1 of 8', '0:15']);
  assert.equal(at(465)[1].value, 'Finish');
  assert.equal(at(470)[0].label, 'Workout complete');
  // unticking resets: ticking again starts from the beginning
  run({ running: false });
  now = 5000000;
  assert.equal(run({ running: true }).items[0].label, 'GET READY');
});

test('phaseAt edges: start, exact boundary and the end', () => {
  const tl = timeline({ work: 20, rest: 10, rounds: 2, sets: 1, setRest: 0, prep: 0, cool: 0, exercises: ['A', 'B'] });
  assert.deepEqual(phaseAt(tl, 0), { done: false, i: 0, left: 20, total: 50 });
  assert.equal(phaseAt(tl, 20).i, 1); // rest starts exactly at 20 s
  assert.equal(tl[2].name, 'B');
  assert.equal(phaseAt(tl, 50).done, true);
});

test('refuses bad settings with a friendly message', () => {
  assert.throws(() => run({ work: '0' }), /at least 1/);
  assert.throws(() => run({ rest: '-5' }), /at least 0/);
  assert.throws(() => run({ rounds: '2.5' }), /whole number/);
  assert.throws(() => run({ rounds: 'eight' }), /valid number/);
  assert.throws(() => run({ sets: '0' }), /at least 1/);
  assert.throws(() => run({ work: '3600', rounds: '10' }), /over 4 hours/);
});
