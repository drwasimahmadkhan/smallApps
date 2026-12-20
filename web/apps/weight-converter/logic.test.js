const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, poundsOunces, tolaMashaRatti } = require('./logic.js');
const run = (value, from, to) => spec.compute({ value, from, to });

test('defaults: 1 kg = 2.2046226 lb (1000 / 453.59237) = 2 lb 3.3 oz', () => {
  const r = run('1', 'kg', 'lb');
  assert.deepEqual(r.items[0], { label: 'Pounds', value: '2.2046226' });
  assert.equal(r.items[1].value, '2 lb 3.3 oz');
  assert.equal(r.items[2].value, '85 tola 8 masha 6.6 ratti'); // 1000 g = 8230.6 ratti
});
test('desi units: 1 tola = 11.6638038 g = 96 ratti; 1 maund = 40 seer', () => {
  assert.equal(run('1', 'tola', 'g').items[0].value, '11.663804');
  assert.equal(run('1', 'tola', 'ratti').items[0].value, '96');
  assert.equal(run('1', 'maund', 'seer').items[0].value, '40');
  assert.equal(run('1', 'ct', 'mg').items[0].value, '200');
});
test('breakdowns', () => {
  assert.equal(tolaMashaRatti(10), '0 tola 10 masha 2.3 ratti'); // 82.3 ratti
  assert.equal(tolaMashaRatti(11.6638038 * 2.5), '2 tola 6 masha 0 ratti');
  assert.equal(poundsOunces(3500), '7 lb 11.5 oz'); // 123.46 oz
});
test('rejects negative, text, overflow and unknown units', () => {
  assert.throws(() => run('-2', 'kg', 'lb'), /at least 0/);
  assert.throws(() => run('', 'kg', 'lb'), /valid number/);
  assert.throws(() => run('1e306', 't', 'mg'), /too large/);
  assert.throws(() => run('1', 'kg', 'stone'), /convert to/);
});
test('re-audit: the 40 kg market maund (crop prices) differs from the old 40-seer maund (40 × 80 × 11.6638038 g = 37.324 kg); 1 stone = 14 lb', () => {
  assert.equal(run('1', 'maund40', 'kg').items[0].value, '40');
  assert.equal(run('1', 'maund', 'kg').items[0].value, '37.324172'); // 3200 tola
  assert.equal(run('1000', 'kg', 'maund40').items[0].value, '25');
  assert.equal(run('1', 'st', 'lb').items[0].value, '14');
  assert.equal(run('1', 'st', 'kg').items[0].value, '6.3502932'); // 14 × 0.45359237
  assert.equal(run('0', 'kg', 'lb').items[1].value, '0 lb 0 oz');
  assert.equal(poundsOunces(28.349523125 * 15.97), '1 lb 0 oz'); // 15.97 oz rounds to 16.0 and carries into a pound
  assert.throws(() => run('1', 'pao', 'kg'), /convert from/);
});
