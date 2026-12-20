const test = require('node:test');
const assert = require('node:assert/strict');
const { tilesNeeded, spec } = require('./logic.js');
const base = { unit: 'm', l: '4', w: '3', tunit: 'cm', tl: '60', tw: '60', waste: '10', box: '4', price: '2500' };
const run = o => spec.compute(Object.assign({}, base, o));

test('tiles: 12 m² / 0.36 m² x 1.1 = 36.7 -> 37; exact fits need no rounding', () => {
  assert.equal(tilesNeeded(12, 0.36, 10), 37);
  assert.equal(tilesNeeded(1, 0.25, 0), 4);
});
test('defaults by hand: 37 tiles = 10 boxes of 4 (40 tiles) costing 25,000 = 2,083.33 per m²', () => {
  const r = run({});
  assert.equal(r.items[0].value, '37');
  assert.equal(r.items[2].value, '10 (40 tiles)');
  assert.equal(r.items[3].value, '25,000');
  assert.equal(r.items[4].value, '2,083.33');
  assert.match(r.items[5].value, /^35 tiles/); // 7 columns (4 / 0.6) x 5 rows (3 / 0.6)
});
test('feet and inches: 10 x 10 ft with 12 in tiles = 100 sq ft -> 105 tiles with 5% extra', () => {
  const r = run({ unit: 'ft', l: '10', w: '10', tunit: 'in', tl: '12', tw: '12', waste: '5', box: '', price: '' });
  assert.equal(r.items[0].value, '105');
  assert.equal(r.items[1].value, '9.29 m² (100.0 sq ft)');
  assert.equal(r.items.length, 3); // no box or cost lines when left blank
});
test('rejects bad sizes, bad box counts, negative price and unknown choices', () => {
  assert.throws(() => run({ l: '0' }), /at least 0.1/);
  assert.throws(() => run({ box: '2.5' }), /whole number/);
  assert.throws(() => run({ box: 'four' }), /valid number/);
  assert.throws(() => run({ price: '-100' }), /at least 0/);
  assert.throws(() => run({ waste: '50' }), /extra/);
  assert.throws(() => run({ unit: 'yd' }), /metres or feet/);
});
test('small rooms: warns when whole rows and columns need more than the estimate', () => {
  // 1.3 x 1.3 m = 1.69 m² / 0.36 = 4.69 x 1.1 = 5.16 -> 6 tiles; but 3 rows x 3 columns of 60 cm tiles = 9
  const r = run({ l: '1.3', w: '1.3', box: '', price: '' });
  assert.equal(r.items[0].value, '6');
  assert.match(r.items.find(i => i.label === 'Warning').value, /buy for 9 tiles/);
  assert.equal(run({}).items.find(i => i.label === 'Warning'), undefined); // 35 <= 37: no warning
});
test('a price without tiles per box is refused rather than ignored', () => {
  assert.throws(() => run({ box: '' }), /tiles per box/);
});
