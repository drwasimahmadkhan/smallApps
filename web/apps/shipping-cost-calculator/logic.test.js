const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const base = { weight: '4.2', length: '40', width: '30', height: '25', parcels: '2', divisor: '5000', firstKg: '0.5', firstPrice: '200', step: '0.5', stepPrice: '100', fuel: '10', other: '0', tax: '16' };

test('hand example: 40x30x25 / 5000 = 6 kg beats 4.2 kg; 200 + 11 x 100 = 1,300 a parcel; x2 + 10% fuel + 16% tax = 3,317.60', () => {
  const r = app.spec.compute(base);
  assert.equal(r.items[0].value, 'Rs 3,317.60');
  assert.equal(r.items[1].value, '6 kg (by size)');
  assert.equal(r.items[3].value, 'Rs 1,300.00');
  assert.deepEqual(r.table.rows.map(x => x[1]), ['2,600.00', '260.00', '0.00', '457.60', '3,317.60']);
});
test('actual weight wins and is rounded up to the next step: 2.1 kg -> 2.5 kg, or 3 kg in 1 kg steps', () => {
  const small = { ...base, length: '20', width: '15', height: '10', parcels: '1', fuel: '0', tax: '0' }; // 0.6 kg volumetric
  const q = app.quote({ ...small, weight: '2.1' });
  assert.equal(q.billed, 2.5);
  assert.equal(q.total, 60000); // 200 + 4 x 100
  const q1 = app.quote({ ...small, weight: '2.1', step: '1', firstKg: '1', firstPrice: '250', stepPrice: '150' });
  assert.equal(q1.billed, 3);
  assert.equal(q1.total, 55000); // 250 + 2 x 150
});
test('a light parcel pays only the first price; exact steps are not rounded up again', () => {
  assert.equal(app.quote({ ...base, weight: '0.2', length: '10', width: '10', height: '10', parcels: '1', fuel: '', tax: '' }).total, 20000);
  const q = app.quote({ ...base, weight: '1.5', length: '10', width: '10', height: '10', parcels: '1', fuel: '', tax: '' });
  assert.equal(q.billed, 1.5);
  assert.equal(q.steps, 2);
});
test('divisor 6000 gives a lighter volumetric weight (30,000 / 6000 = 5 kg)', () => {
  const q = app.quote({ ...base, divisor: '6000' });
  assert.equal(q.volumetric, 5);
  assert.equal(q.billed, 5);
});
test('refuses bad input with a friendly message', () => {
  assert.throws(() => app.spec.compute({ ...base, weight: '0' }), /greater than 0/);
  assert.throws(() => app.spec.compute({ ...base, length: 'big' }), /valid number for Length/);
  assert.throws(() => app.spec.compute({ ...base, parcels: '1.5' }), /whole number/);
  assert.throws(() => app.spec.compute({ ...base, divisor: '1234' }), /valid volumetric divisor/);
  assert.throws(() => app.spec.compute({ ...base, step: '2' }), /valid weight step/);
  assert.throws(() => app.spec.compute({ ...base, stepPrice: '-1' }), /at least 0/);
});
