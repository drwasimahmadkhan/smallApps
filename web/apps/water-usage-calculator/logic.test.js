const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const base = o => Object.assign({ people: '6', uses: JSON.parse(JSON.stringify(app.spec.inputs[1].value)), unit: 'ukgal', tank: '500', tanker: '1000', price: '3500' }, o);

// By hand: 120 + 120 + 48 + 60 + 18 + 300/7 + 10 + 40/7 = 424.571 litres a day
test('defaults by hand: 424.6 litres a day, 70.8 per person', () => {
  const r = app.spec.compute(base());
  assert.equal(r.items[0].value, '424.6 litres (93.4 UK gallons)');
  assert.equal(r.items[1].value, '70.8 litres (within the 50 to 100 L basic-needs guide)');
  assert.equal(r.items[2].value, '12,737 litres (2,802 UK gallons)');
});

test('tank and tanker: 500 UK gal = 2,273 L lasts 5.4 days; 12,737 L is 2.8 tankers of 1,000 gal', () => {
  const r = app.spec.compute(base());
  assert.equal(r.items[3].value, '5.4 days');
  assert.equal(r.items[4].value, 'about 2.8 (Rs 9,806 a month at Rs 3,500 each)');
  assert.equal(r.items[5].value, 'Bucket bath: 120.0 litres a day (28%)');
  const us = app.spec.compute(base({ unit: 'usgal', price: '' }));
  // 500 US gal = 1,892.7 L -> 4.5 days; 12,737 / 3,785.4 = 3.4 tankers
  assert.equal(us.items[3].value, '4.5 days');
  assert.equal(us.items[4].value, 'about 3.4');
});

test('litres only, weekly uses and the low-use flag', () => {
  const r = app.spec.compute({ people: '2', unit: 'litre', tank: '', tanker: '', price: '', uses: [{ name: 'Shower', litres: '35', times: '14', per: 'week' }, { name: 'Other', litres: '20', times: '1' }] });
  // 35 x 14 / 7 = 70 + 20 = 90 a day, 45 each
  assert.equal(r.items[0].value, '90.0 litres');
  assert.equal(r.items[1].value, '45.0 litres (below the 50 to 100 L basic-needs guide)');
  assert.equal(r.items.length, 4);
  assert.deepEqual(r.table.rows[0], ['Shower', '35', '14 a week', '70.0', '77.8%']);
});

test('refuses bad people, litres, options and all-zero use', () => {
  assert.throws(() => app.spec.compute(base({ people: '0' })), /at least 1/);
  assert.throws(() => app.spec.compute(base({ people: '2.5' })), /whole number/);
  assert.throws(() => app.spec.compute(base({ uses: [{ name: 'Bath', litres: 'lots', times: '1' }] })), /valid number for litres for Bath/);
  assert.throws(() => app.spec.compute(base({ uses: [{ name: 'Bath', litres: '20', times: '1', per: 'month' }] })), /Choose a valid "per" for Bath/);
  assert.throws(() => app.spec.compute(base({ uses: [{ name: 'Bath', litres: '0', times: '1' }] })), /no water at all/);
  assert.throws(() => app.spec.compute(base({ unit: 'bucket' })), /Choose a valid unit/);
  assert.throws(() => app.spec.compute(base({ tank: '-5' })), /greater than 0/);
  assert.throws(() => app.spec.compute(base({ uses: [] })), /at least one water use/);
});
