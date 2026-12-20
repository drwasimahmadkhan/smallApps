const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, choose, imperialFor } = require('./logic.js');
const base = { load: '20', loadUnit: 'A', length: '20', lenUnit: 'm', volts: '230', drop: '5', method: 'conduit', ambient: '40' };
const run = o => spec.compute(Object.assign({}, base, o));

// Hand working (BS 7671 4D1A/4D1B): at 40 °C ratings are x 0.87. 1.5 mm² in conduit: 17.5 x 0.87 = 15.2 A, too small for 20 A.
// 2.5 mm²: 24 x 0.87 = 20.9 A, fine. Drop = 18 mV/A/m x 20 A x 20 m = 7.2 V = 3.13% of 230 V, under 5%.
test('20 A over 20 m at 40 °C in conduit needs 2.5 mm² (local 7/29), decided by current', () => {
  const r = run({});
  assert.equal(r.items[0].value, '2.5 mm² copper');
  assert.equal(r.items[1].value, '7/29 (2.98 mm²)');
  assert.equal(r.items[3].value, '20.9 A (x 0.87 for 40 °C)');
  assert.equal(r.items[4].value, '7.20 V (3.13%)');
  assert.equal(r.items[5].value, 'Current rating');
});

test('40 m doubles the drop to 6.26%, so 4 mm² (11 x 20 x 40 = 8.8 V, 3.83%) is chosen for voltage drop', () => {
  const r = run({ length: '40' });
  assert.equal(r.items[0].value, '4 mm² copper');
  assert.equal(r.items[4].value, '8.80 V (3.83%)');
  assert.equal(r.items[5].value, 'Voltage drop over the length');
  assert.deepEqual(r.table.rows[2], ['2.5', '20.9', '6.26', 'Drop too big']);
});

test('4,600 W at 230 V is 20 A; 65.6 ft is 20 m; 7/36 strands hold 7 x pi x (0.4572 mm)² = 4.60 mm²', () => {
  assert.equal(run({ load: '4600', loadUnit: 'W' }).items[2].value, '20.0 A');
  assert.equal(run({ load: '4.6', loadUnit: 'kW', length: '65.6168', lenUnit: 'ft' }).items[0].value, '2.5 mm² copper');
  assert.equal(imperialFor(4).name, '7/36');
  assert.ok(Math.abs(imperialFor(4).mm2 - 4.597) < 0.001);
  assert.equal(choose(10, 10, 230, 5, 'clipped', 30).best.mm2, 1); // 15.5 A clipped at 30 °C
});

test('refuses blank, zero, text, impossible currents and unknown choices', () => {
  assert.throws(() => run({ load: '' }), /valid number/);
  assert.throws(() => run({ load: '0' }), /greater than 0/);
  assert.throws(() => run({ length: 'far' }), /valid number/);
  assert.throws(() => run({ load: '200' }), /more than 35 mm²/);
  assert.throws(() => run({ ambient: '60' }), /room temperature/);
  assert.throws(() => run({ method: 'buried' }), /installation method/);
  assert.throws(() => run({ volts: '12' }), /at least 100/);
});
