const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const base = o => Object.assign({ distance: '600', mileage: '12', price: '265', driver: 'Hamid', driverPays: true, riders: [{ name: 'Faraz', km: '' }, { name: 'Usama', km: '300' }, { name: 'Kiran', km: '450' }], extras: '2000' }, o);

// By hand: 600 / 12 = 50 L x 265 = 13,250; Rs 22.083 a km.
// 0-300 km: 4 people share 6,625 = 1,656.25 each; 300-450: 3 share 3,312.50 = 1,104.17; 450-600: 2 share 3,312.50 = 1,656.25.
test('fuel by hand: 50 litres, Rs 13,250, shared by stretch', () => {
  const r = app.spec.compute(base());
  assert.equal(r.items[0].value, '50.0 litres');
  assert.equal(r.items[1].value, 'Rs 13,250 (Rs 22.08 a km)');
  assert.equal(r.items[2].value, 'Rs 15,250 incl. Rs 2,000 tolls and parking');
  assert.deepEqual(r.table.rows.map(x => x[2]), ['4,416.67', '4,416.67', '1,656.25', '2,760.42']);
});

test('whole-rupee shares add up exactly: 4,917 + 4,917 + 2,156 + 3,260 = 15,250', () => {
  const r = app.spec.compute(base());
  assert.deepEqual(r.bars.map(b => b.value), [4917, 4917, 2156, 3260]);
  assert.equal(r.items[3].value, 'Rs 4,917');
  assert.equal(r.items[5].value, 'Rs 2,156 for 300 km');
  assert.deepEqual(app.wholeRupees([100 / 3, 100 / 3, 100 / 3]), [34, 33, 33]);
});

test('the driver does not pay: riders share each stretch among themselves', () => {
  const r = app.spec.compute(base({ driverPays: false }));
  // 0-300: 6,625 / 3 = 2,208.33; 300-450: 3,312.50 / 2; 450-600: Faraz alone 3,312.50; tolls 666.67 each
  assert.deepEqual(r.table.rows.map(x => x[2]), ['0.00', '7,177.08', '2,208.33', '3,864.58']);
  assert.deepEqual(r.bars.map(b => b.value), [0, 7844, 2875, 4531]);
  assert.equal(r.items.length, 6);
  const alone = app.spec.compute(base({ driverPays: false, riders: [{ name: 'Ali', km: '100' }], extras: '' }));
  // Ali pays the first 100 km (2,208.33); the driver drives the other 500 km alone
  assert.deepEqual(alone.bars.map(b => b.value), [11042, 2208]);
});

test('refuses impossible distances, duplicates and bad numbers with a clear message', () => {
  assert.throws(() => app.spec.compute(base({ riders: [{ name: 'Zoya', km: '700' }] })), /Zoya rode 700 km, more than the 600 km trip/);
  assert.throws(() => app.spec.compute(base({ riders: [{ name: 'hamid', km: '' }] })), /listed twice/);
  assert.throws(() => app.spec.compute(base({ mileage: '0' })), /at least 1/);
  assert.throws(() => app.spec.compute(base({ price: 'Rs 265' })), /valid number for the fuel price/);
  assert.throws(() => app.spec.compute(base({ distance: '' })), /valid number for the trip distance/);
  assert.throws(() => app.spec.compute(base({ riders: [], driverPays: false })), /at least one rider/);
});
