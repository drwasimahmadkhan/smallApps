const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, backup, hm } = require('./logic.js');
const base = { load: '300', volts: '12', ah: '100', count: '1', type: 'tubular', eff: '85' };
const run = o => spec.compute(Object.assign({}, base, o));

// Hand working: 300 W / (0.85 x 12 V) = 29.41 A. 20-hour factor (100 / (29.41 x 20))^0.25 = 0.17^0.25 = 0.642.
// Backup = 80% x 100 Ah / 29.41 A x 0.642 = 1.747 h = 1 h 45 min. Without the factor: 1,200 Wh x 0.8 x 0.85 / 300 = 2.72 h.
test('300 W on one 12 V 100 Ah tubular battery: 1 h 45 min (2 h 43 min if drain rate is ignored)', () => {
  const r = run({});
  assert.equal(r.items[0].value, '1 h 45 min');
  assert.equal(r.items[1].value, '29.4 A (0.29 C)');
  assert.equal(r.items[2].value, '1,200 Wh');
  assert.equal(r.items[3].value, '2 h 43 min');
  assert.equal(r.items[4].value, 'Fine for these batteries');
});

test('two 150 Ah batteries share the load: 14.71 A each, factor 0.51^0.25 = 0.845, 0.8 x 10.2 h x 0.845 = 6 h 54 min', () => {
  assert.equal(run({ ah: '150', count: '2' }).items[0].value, '6 h 54 min');
});

test('light loads never get more than the rated capacity; lithium lasts longer; hm formats', () => {
  const light = backup(60, 12, 100, 1, 'tubular', 0.85); // 5.88 A is above the 20-hour rate of 5 A, so factor (100 / (5.88 x 20))^0.25 = 0.85^0.25
  assert.ok(Math.abs(light.hours - 0.8 * 100 / (60 / 10.2) * Math.pow(0.85, 0.25)) < 1e-9);
  const veryLight = backup(10, 12, 100, 1, 'tubular', 0.85); // 0.98 A: capped at plain 80 Ah / 0.98 A
  assert.ok(Math.abs(veryLight.hours - 0.8 * 100 / (10 / 10.2)) < 1e-9);
  assert.ok(backup(300, 12, 100, 1, 'lithium', 0.85).hours > 2.7);
  assert.equal(hm(0.5), '30 min');
  assert.equal(hm(26.25), '26 h 15 min');
});

test('the table covers half to double the load, and a huge load is flagged', () => {
  const r = run({});
  assert.deepEqual(r.table.rows.map(x => x[0]), ['150 W', '225 W', '300 W', '450 W', '600 W']);
  assert.equal(r.table.rows[2][1], '1 h 45 min');
  assert.match(run({ load: '1200' }).items[4].value, /Very heavy/);
});

test('refuses blank, zero, words, fractional battery counts, bad voltages and types', () => {
  assert.throws(() => run({ load: '' }), /valid number/);
  assert.throws(() => run({ load: '0' }), /at least 1/);
  assert.throws(() => run({ ah: 'lots' }), /valid number/);
  assert.throws(() => run({ count: '1.5' }), /whole number/);
  assert.throws(() => run({ volts: '6' }), /valid battery voltage/);
  assert.throws(() => run({ type: 'nicad' }), /valid battery type/);
  assert.throws(() => run({ eff: '120' }), /at most 100/);
});
