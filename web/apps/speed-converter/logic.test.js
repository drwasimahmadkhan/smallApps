const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, timeFor } = require('./logic.js');
const run = (value, from, to) => spec.compute({ value, from, to });

test('defaults: 100 km/h = 62.137119 mph, covers 100 km in 1 hour', () => {
  const r = run('100', 'kmh', 'mph');
  assert.deepEqual(r.items[0], { label: 'mph', value: '62.137119' });
  assert.equal(r.items[1].value, '1 h 0 min');
  assert.equal(r.items[2].value, '0 min 36 s'); // 3600 s / 100
});
test('known values: 36 km/h = 10 m/s, 1 mph = 1.609344 km/h, 1 knot = 1.852 km/h', () => {
  assert.equal(run('36', 'kmh', 'ms').items[0].value, '10');
  assert.equal(run('1', 'mph', 'kmh').items[0].value, '1.609344');
  assert.equal(run('1', 'kn', 'kmh').items[0].value, '1.852');
});
test('time to cover 100 km: 50 km/h takes 2 h; 0 never arrives', () => {
  const r = run('50', 'kmh', 'mph');
  assert.equal(r.items[1].value, '2 h 0 min');
  assert.equal(r.items[2].value, '1 min 12 s');
  assert.equal(run('0', 'kmh', 'mph').items[1].value, 'Never (speed is 0)');
  assert.equal(timeFor(100000, 1e-7), 'More than 100,000 years');
});
test('rejects negative, text and unknown units', () => {
  assert.throws(() => run('-30', 'kmh', 'mph'), /at least 0/);
  assert.throws(() => run('fast', 'kmh', 'mph'), /valid number/);
  assert.throws(() => run('1', 'kmh', 'mach'), /convert to/);
});
