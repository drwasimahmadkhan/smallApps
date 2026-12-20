const test = require('node:test');
const assert = require('node:assert/strict');
const { cost, spec } = require('./logic.js');

test('km per litre round trip: 200 km at 10 km/l = 20 l x 250 = 5,000', () => {
  const r = cost(100, 10, 'kml', 250, true, 2);
  assert.equal(r.litres, 20); assert.equal(r.total, 5000); assert.equal(r.each, 2500);
});
test('litres per 100 km: 200 km at 8 l/100 km = 16 l', () => { const r = cost(200, 8, 'l100', 100, false, 1); assert.equal(r.litres, 16); assert.equal(r.perKm, 8); });
test('defaults by hand: 760 km / 12 km/l = 63.3 l x 265 = 16,783.33', () => {
  const r = spec.compute({ km: '380', mileage: '12', unit: 'kml', price: '265', round: true, people: '1' });
  assert.equal(r.items[0].value, '16,783.33');
  assert.equal(r.items[1].value, '63.3 litres');
  assert.equal(r.items[2].value, '760 km');
  assert.equal(r.items[4].value, '22.08');
});
test('one way shared by 4', () => {
  const r = spec.compute({ km: '380', mileage: '12', unit: 'kml', price: '265', round: false, people: '4' });
  assert.equal(r.items[3].value, '2,097.92');
});
test('rejects zero mileage, bad people and bad unit', () => {
  const ok = { km: '100', mileage: '10', unit: 'kml', price: '250', round: false, people: '1' };
  assert.throws(() => spec.compute({ ...ok, mileage: '0' }), /greater than 0/);
  assert.throws(() => spec.compute({ ...ok, people: '1.5' }), /whole number/);
  assert.throws(() => spec.compute({ ...ok, unit: 'mpg' }), /fuel average/);
  assert.throws(() => spec.compute({ ...ok, km: 'far' }), /valid number/);
});
test('re-audit: unit equivalence, short trips, price cap and hex input', () => {
  const base = { km: '380', mileage: '12', unit: 'kml', price: '265', round: true, people: '1' };
  assert.equal(spec.compute(base).items[5].value, '8.3 litres per 100 km'); // 100 / 12
  assert.equal(spec.compute({ ...base, unit: 'l100', mileage: '8' }).items[5].value, '12.5 km per litre'); // 100 / 8
  // 2 km one way at 12 km/l = 0.17 l (not rounded to 0.2 or 0)
  const short = spec.compute({ ...base, km: '2', round: false });
  assert.equal(short.items[1].value, '0.17 litres');
  assert.equal(short.items[2].value, '2.0 km');
  assert.equal(spec.compute({ ...base, people: '' }).items[3].value, '16,783.33');
  assert.throws(() => spec.compute({ ...base, price: '1e300' }), /at most/);
  assert.throws(() => spec.compute({ ...base, km: '0x10' }), /valid number for Distance/);
});
