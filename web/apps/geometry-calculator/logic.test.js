const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, compute } = require('./logic.js');
const run = o => spec.compute(Object.assign({ shape: 'rectangle', a: '12', b: '8', c: '', h: '', n: '6', unit: 'ft' }, o));
const near = (x, y) => assert.ok(Math.abs(x - y) < 1e-4, `${x} should be about ${y}`);

test('rectangle 12 x 8 ft: area 96 ft², perimeter 40 ft, diagonal √208 = 14.4222 ft, 8.9187 m²', () => {
  const r = run({});
  assert.equal(r.items[0].value, '96 ft²');
  assert.equal(r.items[1].value, '40 ft');
  assert.equal(r.items[2].value, '14.4222 ft');
  assert.equal(r.items[3].value, '8.9187 m²'); // 96 x 0.09290304
});
test('3-4-5 triangle by Heron: s = 6, area √(6·3·2·1) = 6, right angle opposite 5', () => {
  const r = compute('triangle3', { a: 3, b: 4, c: 5 });
  near(r.area, 6); near(r.perimeter, 12);
  assert.match(r.extra[1][1], /90\.00°$/);
  near(compute('triangleBH', { a: 10, h: 4 }).area, 20);
});
test('circle r 7: 49π = 153.938 and 14π = 43.982; semicircle perimeter 7π + 14', () => {
  near(compute('circle', { a: 7 }).area, 153.93804);
  near(compute('circle', { a: 7 }).perimeter, 43.98230);
  near(compute('semicircle', { a: 7 }).perimeter, 35.99115);
});
test('trapezium 10 and 6, height 3: area 24, legs √13, perimeter 23.2111; rhombus 6 and 8 diagonals', () => {
  const t = compute('trapezium', { a: 10, b: 6, h: 3 });
  near(t.area, 24); near(t.perimeter, 16 + 2 * Math.sqrt(13));
  const r = compute('rhombus', { a: 6, b: 8 });
  near(r.area, 24); near(r.perimeter, 20);
});
test('regular hexagon side 2 = 3√3/2 × 4 = 10.3923; ellipse 5 by 3 perimeter 25.527 (Ramanujan)', () => {
  near(compute('polygon', { a: 2, n: 6 }).area, 6 * Math.sqrt(3));
  near(compute('polygon', { a: 1, n: 4 }).area, 1);
  const e = compute('ellipse', { a: 5, b: 3 });
  near(e.area, 15 * Math.PI);
  assert.ok(Math.abs(e.perimeter - 25.5270) < 1e-3);
  assert.equal(run({ shape: 'triangleBH', a: '10', h: '4' }).items[1].value, 'Needs all three sides');
});
test('refuses impossible triangles, missing sides, zero and text, and odd polygons', () => {
  assert.throws(() => run({ shape: 'triangle3', a: '1', b: '2', c: '3' }), /cannot make a triangle/);
  assert.throws(() => run({ shape: 'triangle3', c: '' }), /Side c is needed for a triangle/);
  assert.throws(() => run({ a: '0' }), /greater than 0/);
  assert.throws(() => run({ b: 'eight' }), /valid number/);
  assert.throws(() => run({ shape: 'polygon', n: '2' }), /at least 3/);
  assert.throws(() => run({ shape: 'parallelogram', b: '5', h: '6' }), /cannot be more than its slanted side/);
  assert.throws(() => run({ shape: 'star' }), /Choose a valid shape/);
  assert.throws(() => run({ unit: 'cubit' }), /Choose a valid unit/);
});
