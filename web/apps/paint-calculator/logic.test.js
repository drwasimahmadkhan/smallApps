const test = require('node:test');
const assert = require('node:assert/strict');
const { wallArea, tins, spec } = require('./logic.js');
const base = { l: '4', w: '3.5', h: '2.7', doors: '1', windows: '1', ceiling: false, coats: '2', cover: '10', sizes: '1, 4, 10' };
const run = o => spec.compute(Object.assign({}, base, o));

test('wall area: 2 x (4 + 3.5) x 2.7 = 40.5 m² minus door 1.9 and window 1.5 = 37.1 m²', () => {
  assert.ok(Math.abs(wallArea(4, 3.5, 2.7, 1, 1) - 37.1) < 1e-9);
  assert.equal(wallArea(1, 1, 1, 10, 0), 0);
});
test('tins: least paint left over, then fewest tins', () => {
  assert.deepEqual(tins(8.2, [1, 4, 10]), [[4, 2], [1, 1]]);
  assert.deepEqual(tins(9.5, [1, 4, 10]), [[10, 1]]);
  assert.deepEqual(tins(0.3, [4]), [[4, 1]]);
  assert.deepEqual(tins(11, [4, 10]), [[4, 3]]); // 12 L beats 14 L
});
test('defaults by hand: 37.1 m² x 2 coats / 10 m² per L x 1.1 = 8.2 L; buy 2 x 4 L + 1 x 1 L', () => {
  const r = run({});
  assert.equal(r.items[0].value, '8.2 litres');
  assert.equal(r.items[1].value, '2 × 4 L + 1 × 1 L');
  assert.equal(r.items[3].value, '0.8 litres'); // 9 - 8.162
});
test('ceiling adds 4 x 3.5 = 14 m²: 51.1 m² needs 11.2 L', () => {
  const r = run({ ceiling: true });
  assert.equal(r.items[0].value, '11.2 litres');
  assert.equal(r.items[2].value, '51.1 m² (walls 37.1 + ceiling 14.0)');
});
test('a warehouse-sized job finishes quickly instead of freezing', () => {
  const t = Date.now();
  const r = run({ l: '100', w: '100', h: '20', doors: '0', windows: '0', ceiling: true, coats: '5', cover: '1', sizes: '0.1, 50, 3.7' });
  assert.equal(r.items[1].value, '1,980 × 50 L');
  assert.ok(Date.now() - t < 2000);
});
test('rejects bad numbers, no tin sizes and doors filling the walls', () => {
  assert.throws(() => run({ l: '-4' }), /at least 0.3/);
  assert.throws(() => run({ coats: '1.5' }), /whole number/);
  assert.throws(() => run({ sizes: '' }), /tin size/);
  assert.throws(() => run({ sizes: '1, big' }), /valid number/);
  assert.throws(() => run({ l: '1', w: '1', h: '1', doors: '10' }), /all the wall area/);
});
test('re-audit by hand in feet: a 12 x 14 ft room with 10 ft walls', () => {
  // 2 x (12 + 14) x 10 = 520 sq ft = 48.31 m²; minus door 1.9 and window 1.5 = 44.91 m²
  // x 2 coats / 10 m² per L x 1.1 = 9.88 L; one 10 L tin (1,000 cl, same as 4 + 4 + 1 + 1 but fewer tins)
  const r = run({ unit: 'ft', l: '12', w: '14', h: '10' });
  assert.equal(r.items[0].value, '9.9 litres');
  assert.equal(r.items[1].value, '1 × 10 L');
  assert.equal(r.items[2].value, '44.9 m² (483 sq ft)');
  assert.equal(r.items[3].value, '0.1 litres');
  assert.throws(() => run({ unit: 'ft', h: '2' }), /at least 3.3/);
  assert.throws(() => run({ unit: 'yards' }), /valid unit/);
});
