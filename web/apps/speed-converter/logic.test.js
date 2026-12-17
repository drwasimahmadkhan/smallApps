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
  assert.equal(timeFor(100000, 1e-9), 'More than 100,000 years'); // 1e14 s is about 3.2 million years
});
test('rejects negative, text and unknown units', () => {
  assert.throws(() => run('-30', 'kmh', 'mph'), /at least 0/);
  assert.throws(() => run('fast', 'kmh', 'mph'), /valid number/);
  assert.throws(() => run('1', 'kmh', 'mach'), /convert to/);
});

test('re-audit: slow speeds by hand: 100 km at 1e-7 m/s is 1e12 s = 277,777,777 h 47 min, about 31,688 years', () => {
  // 1e12 / 3600 = 277,777,777.78 h; 0.78 h = 46.7 min; 1e12 / 31,557,600 s per year = 31,688.1 years
  assert.equal(timeFor(100000, 1e-7), '277,777,777 h 47 min (about 31,688 years)');
  // 0.0001 km/h: 1,000,000 h = 114 years (the old code wrongly said 'more than 100,000 years')
  assert.equal(run('0.0001', 'kmh', 'mph').items[1].value, '1,000,000 h 0 min (about 114 years)');
  // rounding up to a whole hour keeps the thousands comma: 1,999 h 59 min 50 s
  assert.equal(timeFor(1999 * 3600 + 3590, 1), '2,000 h 0 min');
});
