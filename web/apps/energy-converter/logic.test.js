const test = require('node:test');
const assert = require('node:assert/strict');
const { spec } = require('./logic.js');
const run = (value, from, to) => spec.compute({ value, from, to });

test('defaults: 1 kWh = 860.42065 kcal (3.6e6 J / 4184) and runs a 100 W bulb 10 hours', () => {
  const r = run('1', 'kwh', 'kcal');
  assert.deepEqual(r.items[0], { label: 'Kilocalories (food Calories)', value: '860.42065' });
  assert.equal(r.items[1].value, '10 hours');
});
test('1 kWh = 3,412.1416 BTU; 1 kcal = 4.184 kJ; 1 Wh = 3,600 J', () => {
  assert.equal(run('1', 'kwh', 'btu').items[0].value, '3,412.1416');
  assert.equal(run('1', 'kcal', 'kj').items[0].value, '4.184');
  assert.equal(run('1', 'wh', 'j').items[0].value, '3,600');
});
test('tiny and huge values: 1 eV = 4.45049 × 10⁻²⁶ kWh; 1 kWh = 2.24694 × 10²⁵ eV', () => {
  assert.equal(run('1', 'ev', 'kwh').items[0].value, '4.45049 × 10⁻²⁶');
  assert.equal(run('1', 'kwh', 'ev').items[0].value, '2.24694 × 10²⁵');
});
test('rejects negative, text, overflow and unknown units', () => {
  assert.throws(() => run('-1', 'kwh', 'j'), /at least 0/);
  assert.throws(() => run('x', 'kwh', 'j'), /valid number/);
  assert.throws(() => run('1e300', 'kwh', 'ev'), /too large/);
  assert.throws(() => run('1', 'therm', 'j'), /convert from/);
});
test('food energy: 2,000 kcal = 8,368 kJ = 2.3244 kWh, enough for a 100 W bulb for 23.244 hours', () => {
  const r = run('2000', 'kcal', 'kj');
  assert.equal(r.items[0].value, '8,368');
  assert.equal(r.items[1].value, '23.244444 hours'); // 8,368,000 J / 100 W / 3,600
  assert.equal(run('2000', 'kcal', 'kwh').items[0].value, '2.3244444');
});
test('gas: 1 MMBtu = 1,055,055,852.62 J / 3.6e6 = 293.07107 kWh; 10 MMBtu = 10,000,000 BTU', () => {
  assert.equal(run('1', 'mmbtu', 'kwh').items[0].value, '293.07107');
  assert.equal(run('10', 'mmbtu', 'btu').items[0].value, '10,000,000');
  assert.throws(() => run('', 'mmbtu', 'kwh'), /valid number/);
});
