const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../../shared/lib.js');
const app = require('./logic.js');
const defaults = () => Object.fromEntries(app.spec.inputs.map(i => [i.id, i.value]));
const run = over => app.spec.compute(Object.assign(defaults(), over));

test('noise colours match theory: white RMS 1/√3 = 0.577 with no correlation; brown, a leaky sum with factor 1/1.02, has lag-1 correlation 0.980', () => {
  const n = 200000;
  const w = app.noise('white', n, L.rng(7)), p = app.noise('pink', n, L.rng(7)), b = app.noise('brown', n, L.rng(7));
  assert.ok(Math.abs(app.rms(w) - 1 / Math.sqrt(3)) < 0.005);
  assert.ok(Math.abs(app.lag1(w)) < 0.01);
  assert.ok(Math.abs(app.lag1(b) - 1 / 1.02) < 0.005);
  // brown RMS by hand: 3.5 × sqrt((0.02/1.02)² × (1/3) / (1 - (1/1.02)²)) = 0.201
  assert.ok(Math.abs(app.rms(b) - 0.201) < 0.01);
  const pl = app.lag1(p);
  assert.ok(pl > app.lag1(w) + 0.5 && pl < app.lag1(b), 'pink sits between white and brown');
  for (const s of [w, p, b]) assert.ok(s.every(x => x >= -1 && x <= 1));
  assert.deepEqual(Array.from(app.noise('pink', 5, L.rng(3))), Array.from(app.noise('pink', 5, L.rng(3))));
});

test('the loop has no seam: out[n-1] then out[0] are two samples that followed each other in the source', () => {
  const s = app.noise('brown', 1100, L.rng(1));
  const out = app.loopable(s, 1000, 100, false);
  assert.equal(out.length, 1000);
  assert.equal(out[0], s[1000]); // blend starts fully on the sample after the end
  assert.equal(out[999], s[999]);
  assert.equal(out[100], s[100]); // after the blend the source is untouched
  assert.equal(out[50], s[50] * 0.5 + s[1050] * 0.5);
});

test('timer: 25 minutes counts down from the moment Play is ticked, then finishes; level 30% = 0.09 gain = -20.9 dB', () => {
  let t = 1_000_000;
  app.clock.now = () => t;
  assert.equal(run({}).items[0].value, 'Tick "Play" to start');
  assert.equal(run({}).items[1].value, '30% (-20.9 dB)');
  run({ play: true });
  t += 60_000;
  const r = run({ play: true });
  assert.equal(r.items[0].value, '24:00 left');
  assert.equal(r.bars[0].display, '4%');
  t += 24 * 60_000;
  const f = run({ play: true });
  assert.equal(f.items[0].label, 'Finished');
  assert.equal(f.items[0].value, 'Played for 25:00');
  run({ play: false });
  const forever = run({ play: true, minutes: '0' });
  assert.equal(forever.items[0].value, '0:00 so far');
  assert.equal(forever.items[2].value, 'Plays until you untick Play');
  run({ play: false });
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => run({ volume: '0' }), /at least 1/);
  assert.throws(() => run({ volume: '150' }), /at most 100/);
  assert.throws(() => run({ volume: 'loud' }), /valid number for volume/);
  assert.throws(() => run({ minutes: '-5' }), /at least 0/);
  assert.throws(() => run({ minutes: '0.05', fade: '5' }), /fade-in must be shorter/);
  assert.throws(() => run({ kind: 'blue' }), /Choose a valid sound/);
});
