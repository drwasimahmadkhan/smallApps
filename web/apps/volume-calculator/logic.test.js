const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, compute } = require('./logic.js');
const run = o => spec.compute(Object.assign({ shape: 'cylinder', a: '0.5', b: '', h: '1.2', diameter: false, unit: 'm' }, o));
const near = (x, y) => assert.ok(Math.abs(x - y) < 1e-6, `${x} should be about ${y}`);

test('tank: cylinder r 0.5 m, h 1.2 m = 0.3π = 0.942478 m³ = 942.48 L = 207.32 UK gallons', () => {
  const r = run({});
  assert.equal(r.items[0].value, '0.9425 m³');
  assert.equal(r.items[1].value, '942.48 litres');
  assert.equal(r.items[2].value, '207.32 imperial (UK) or 248.98 US');
  assert.equal(r.items[3].value, '5.3407 m²'); // 2π x 0.5 x 1.7 = 1.7π
});
test('diameter 1 m is the same tank; diameter ignored for a box', () => {
  assert.equal(run({ a: '1', diameter: true }).items[1].value, '942.48 litres');
  const box = run({ shape: 'cuboid', a: '2', b: '3', h: '4', diameter: true });
  assert.equal(box.items[0].value, '24 m³');
  assert.equal(box.items[3].value, '52 m²');
  assert.match(box.note, /ignored/);
});
test('cone r 3, h 4 cm: 12π = 37.699 cm³, slant 5, surface 24π; = 0.0377 litres = 37.7 ml', () => {
  const c = compute('cone', { a: 3, h: 4 });
  near(c.volume, 12 * Math.PI); near(c.surface, 24 * Math.PI);
  const r = run({ shape: 'cone', a: '3', h: '4', unit: 'cm' });
  assert.equal(r.items[1].value, '0.0377 litres (37.7 ml)');
  assert.equal(r.items[4].value, '5 cm');
});
test('sphere r 3: 36π for both volume and surface; hemisphere 18π and 27π; cube 2: 8 and 24', () => {
  near(compute('sphere', { a: 3 }).volume, 36 * Math.PI);
  near(compute('sphere', { a: 3 }).surface, 36 * Math.PI);
  near(compute('hemisphere', { a: 3 }).volume, 18 * Math.PI);
  near(compute('hemisphere', { a: 3 }).surface, 27 * Math.PI);
  near(compute('cube', { a: 2 }).volume, 8);
  near(compute('pyramid', { a: 6, h: 4 }).surface, 96); // slant 5: 36 + 2 x 6 x 5
});
test('1 ft cube = 28.3168 litres; 10 m cube shows cubic metres', () => {
  assert.equal(run({ shape: 'cube', a: '1', unit: 'ft' }).items[1].value, '28.32 litres');
  assert.equal(run({ shape: 'cube', a: '10' }).items[4].value, '1,000 m³');
});
test('refuses missing height, zero, negative, text and huge sizes', () => {
  assert.throws(() => run({ h: '' }), /Height h is needed for a cylinder/);
  assert.throws(() => run({ a: '0' }), /greater than 0/);
  assert.throws(() => run({ a: '-2' }), /greater than 0/);
  assert.throws(() => run({ a: 'half' }), /valid number/);
  assert.throws(() => run({ a: '1e7' }), /at most 1000000/);
  assert.throws(() => run({ shape: 'torus' }), /Choose a valid shape/);
});
