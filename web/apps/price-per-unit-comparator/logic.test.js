const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const defaults = { options: app.spec.inputs[0].value };

test('defaults by hand: 450/kg, 250 for 500 g = 500/kg, 2,100 for 5 kg = 420/kg', () => {
  const r = app.spec.compute(defaults);
  assert.equal(r.items[0].value, 'Rice 5 kg bag (420.00 per kg)');
  assert.equal(r.items[1].value, 'Rice 500 g (500.00 per kg)');
  assert.equal(r.items[2].value, '19.0%'); // 500 / 420 - 1 = 0.1905
  assert.equal(r.items[4].value, '500.00 per kg · 50.00 per 100 g');
  assert.deepEqual(r.table.rows.map(x => x[5]), ['cheapest', '+7.1%', '+19.0%']); // 450 / 420 - 1 = 0.0714
});

test('multi-packs and litres: 6 x 250 ml for 600 is 400 a litre, a 1.5 l bottle for 420 is 280 a litre', () => {
  const r = app.spec.compute({ options: [
    { name: 'Six cans', price: '600', size: '250', unit: 'ml', packs: '6' },
    { name: 'Big bottle', price: '420', size: '1.5', unit: 'l', packs: '1' }] });
  // 600 / 1.5 l = 400 per litre; 420 / 1.5 l = 280 per litre.
  assert.equal(r.items[0].value, 'Big bottle (280.00 per litre)');
  assert.equal(r.table.rows[1][1], '1,500 ml');
  assert.equal(r.table.rows[1][3], '400.00');
});

test('eggs: 1 dozen for 360 equals 30 pieces for 900, both 30 a piece', () => {
  const r = app.spec.compute({ options: [
    { name: 'Dozen', price: '360', size: '1', unit: 'dozen', packs: '' },
    { name: 'Tray', price: '900', size: '30', unit: 'pcs', packs: '1' }] });
  assert.equal(r.items[0].value, 'Dozen = Tray (30.00 per piece)');
  assert.equal(r.items[4].value, '30.00 per piece · 300.00 per 10 pieces');
  assert.equal(r.items[2].value, '0.0%');
});

test('refuses bad input with a friendly message', () => {
  const ok = { name: 'A', price: '100', size: '1', unit: 'kg', packs: '1' };
  assert.throws(() => app.spec.compute({ options: [ok] }), /at least two options/);
  assert.throws(() => app.spec.compute({ options: [ok, { ...ok, unit: 'l' }] }), /measured the same way/);
  assert.throws(() => app.spec.compute({ options: [ok, { ...ok, price: 'free' }] }), /valid number for A price/);
  assert.throws(() => app.spec.compute({ options: [ok, { ...ok, size: '0' }] }), /greater than 0/);
  assert.throws(() => app.spec.compute({ options: [ok, { ...ok, packs: '1.5' }] }), /whole number/);
  assert.throws(() => app.spec.compute({ options: [ok, { ...ok, unit: 'oz' }] }), /choose a unit/);
});
