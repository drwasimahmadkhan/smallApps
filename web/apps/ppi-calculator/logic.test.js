const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, ppi, blendDistance } = require('./logic.js');
const run = v => spec.compute(Object.assign({ w: '1920', h: '1080', diag: '24', unit: 'in', dist: '' }, v));

test('a 24 inch 1080p monitor: √(1920² + 1080²) = 2202.9 pixels across / 24 = 91.79 PPI', () => {
  const r = run({});
  assert.equal(r.items[0].value, '91.79 PPI (36.14 pixels per cm)');
  assert.equal(r.items[1].value, '0.2767 mm'); // 25.4 / 91.79
  assert.equal(r.items[2].value, '2,073,600 (2.07 megapixels)');
  assert.equal(r.items[4].value, '16:9');
});

test('known phones: 1080p at 5.5" is 401 PPI; 2532 × 1170 at 6.1" is about 457 (maker says 460)', () => {
  assert.equal(Math.round(ppi(1920, 1080, 5.5)), 401);
  assert.equal(Math.round(ppi(2532, 1170, 6.1)), 457);
  // a 4K TV given in cm: 81.28 cm = 32 in; 4405.9 / 32 = 137.68
  assert.equal(run({ w: '3840', h: '2160', diag: '81.28', unit: 'cm' }).items[0].value, '137.68 PPI (54.21 pixels per cm)');
});

test('pixels blend at 1 arc-minute: 1 / (91.79 × tan(1/60°)) = 37.45 in = 95 cm; at 60 cm that is 37.8 pixels per degree', () => {
  const r = run({ dist: '60' });
  assert.equal(r.items[5].value, '95 cm (37.5 in) away, for 20/20 vision');
  assert.equal(r.items[6].value, '37.8 pixels per degree: single pixels can be seen by sharp eyes');
  assert.ok(Math.abs(blendDistance(3437.75) - 1) < 1e-4); // 3437.75 PPI blends at one inch
  assert.match(run({ diag: '5.5', dist: '30' }).items[6].value, /too fine/);
});

test('the table halves and doubles the diagonal: half the size, double the PPI', () => {
  const r = run({});
  assert.deepEqual(r.table.rows[0], ['12', '183.6', '48']);
  assert.equal(r.table.rows[2][1], '91.8');
  assert.equal(r.table.rows[4][1], '45.9');
});

test('refuses bad resolutions and sizes with a friendly message', () => {
  assert.throws(() => run({ w: '1920.5' }), /whole number/);
  assert.throws(() => run({ h: '0' }), /at least 1/);
  assert.throws(() => run({ diag: 'abc' }), /valid number/);
  assert.throws(() => run({ diag: '0.3' }), /half an inch/);
  assert.throws(() => run({ dist: '-1' }), /greater than 0/);
  assert.throws(() => run({ unit: 'mm' }), /Choose a valid unit/);
});
