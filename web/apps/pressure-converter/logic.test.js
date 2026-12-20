const test = require('node:test');
const assert = require('node:assert/strict');
const { spec } = require('./logic.js');
const run = (value, from, to) => spec.compute({ value, from, to });

test('defaults: 32 psi = 2.2063223 bar (32 x 6894.757 Pa)', () => {
  const r = run('32', 'psi', 'bar');
  assert.deepEqual(r.items[0], { label: 'Bar', value: '2.2063223' });
  assert.equal(r.items[1].value, '22.498227 m'); // 220,632 Pa / (1000 kg/m³ x 9.80665)
});
test('1 atm = 101.325 kPa = 1.01325 bar = 759.99989 conventional mmHg (133.322387415 Pa each)', () => {
  assert.equal(run('1', 'atm', 'mmhg').items[0].value, '759.99989');
  assert.equal(run('1', 'atm', 'kpa').items[0].value, '101.325');
  assert.equal(run('1', 'atm', 'bar').items[0].value, '1.01325');
});
test('1 bar = 14.503774 psi = 1,000 millibar; 1 kgf/cm² = 0.980665 bar', () => {
  assert.equal(run('1', 'bar', 'psi').items[0].value, '14.503774');
  assert.equal(run('1', 'bar', 'mbar').items[0].value, '1,000');
  assert.equal(run('1', 'kgcm2', 'bar').items[0].value, '0.980665');
});
test('rejects negative, text, overflow and unknown units', () => {
  assert.throws(() => run('-1', 'psi', 'bar'), /at least 0/);
  assert.throws(() => run('high', 'psi', 'bar'), /valid number/);
  assert.throws(() => run('1e305', 'mpa', 'pa'), /too large/);
  assert.throws(() => run('1', 'psi', 'torrr'), /convert to/);
});
test('re-audit: tyre and weather checks by hand: 220 kPa = 31.908302 psi; 1 atm = 29.921256 inHg; 1 bar is a 10.197162 m water column', () => {
  assert.equal(run('220', 'kpa', 'psi').items[0].value, '31.908302'); // 220,000 / 6,894.757
  assert.equal(run('1', 'atm', 'inhg').items[0].value, '29.921256'); // 101,325 / 3,386.3886
  assert.equal(run('1', 'bar', 'pa').items[1].value, '10.197162 m'); // 100,000 / 9,806.65
  assert.equal(run('1', 'pa', 'mpa').items[0].value, '0.000001');
  assert.equal(run('0', 'psi', 'bar').items[0].value, '0');
  assert.throws(() => run('', 'psi', 'bar'), /valid number/);
  assert.throws(() => run('1', 'stone', 'bar'), /convert from/);
});
