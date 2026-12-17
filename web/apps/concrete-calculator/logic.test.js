const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, volumeM3, materials } = require('./logic.js');
const base = { shape: 'rect', units: 'ft', len: '10', wid: '10', thick: '4', dia: '12', count: '1', mix: '1:2:4', waste: '5' };
const run = o => spec.compute(Object.assign({}, base, o));

// Hand working: 10 x 10 ft slab, 4 in thick = 100 x 1/3 = 33.33 cft = 0.944 m³. Dry = 33.33 x 1.54 x 1.05 = 53.9 cft;
// 1:2:4 is 7 parts: cement 7.7 cft / 1.226 cft per bag = 6.28 bags (buy 7), sand 15.4 cft, crush 30.8 cft.
test('default 10 x 10 ft x 4 in slab, 1:2:4, 5% wastage: 7 bags, 15.4 cft sand, 30.8 cft crush', () => {
  const r = run({});
  assert.equal(r.items[0].value, '33.33 cft (0.944 m³)');
  assert.equal(r.items[1].value, '7 bags of 50 kg (6.28 exactly)');
  assert.equal(r.items[2].value, '15.4 cft (0.436 m³)');
  assert.equal(r.items[3].value, '30.8 cft (0.872 m³)');
  assert.equal(r.items[4].value, '53.90 cft');
});

test('round column: 12 in across, 10 ft high = pi x 0.5² x 10 = 7.85 cft; four of them = 31.42 cft', () => {
  assert.equal(run({ shape: 'round' }).items[0].value, '7.85 cft (0.222 m³)');
  assert.equal(run({ shape: 'round', count: '4' }).items[0].value, '31.42 cft (0.890 m³)');
});

test('metric: 1 m³ (2 m x 5 m x 10 cm) of 1:1.5:3 with no wastage needs 1.54/5.5 m³ cement = 8.06 bags', () => {
  const wet = volumeM3('rect', 'm', 2, 5, 10, 0, 1);
  assert.ok(Math.abs(wet - 1) < 1e-12);
  const m = materials(1, [1, 1.5, 3], 0);
  assert.ok(Math.abs(m.bags - 1.54 / 5.5 / (50 / 1440)) < 1e-9);
  assert.equal(run({ units: 'm', len: '2', wid: '5', thick: '10', mix: '1:1.5:3', waste: '0' }).items[1].value, '9 bags of 50 kg (8.06 exactly)');
});

test('refuses blank, zero, words, fractions of a piece, odd shapes and unknown mixes', () => {
  assert.throws(() => run({ len: '' }), /valid number/);
  assert.throws(() => run({ thick: '0' }), /greater than 0/);
  assert.throws(() => run({ wid: 'wide' }), /valid number/);
  assert.throws(() => run({ count: '1.5' }), /whole number/);
  assert.throws(() => run({ shape: 'cone' }), /Choose a shape/);
  assert.throws(() => run({ mix: '1:4:8' }), /valid mix/);
  assert.throws(() => run({ shape: 'round', dia: '-12' }), /greater than 0/);
});
