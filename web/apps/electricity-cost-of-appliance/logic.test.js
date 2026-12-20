const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, readRows, costs } = require('./logic.js');
const defaults = () => JSON.parse(JSON.stringify(spec.inputs[0].value));
const run = o => spec.compute(Object.assign({ items: defaults(), rate: '60', days: '30' }, o));

// Hand working for the default list (Wh a day): fans 80 x 3 x 12 = 2,880; AC 1,100 x 8 = 8,800; fridge 100 x 24 = 2,400;
// bulbs 12 x 6 x 6 = 432; iron 1,000 x 0.5 = 500. Total 15,012 Wh = 15.012 kWh a day.
// Month: 15.012 x 30 = 450.36 kWh x Rs 60 = Rs 27,021.6. Year: 15.012 x 365 x 60 = Rs 328,762.8.
test('default home at Rs 60 a unit: 450.4 units and Rs 27,022 a month', () => {
  const r = run({});
  assert.equal(r.items[0].value, 'Rs 27,022');
  assert.equal(r.items[1].value, '450.4 kWh');
  assert.equal(r.items[2].value, 'Rs 901 (15.01 kWh)');
  assert.equal(r.items[3].value, 'Rs 328,763');
});

test('the AC is the biggest cost: 8.8 kWh x 30 x 60 = Rs 15,840, 8.8 / 15.012 = 59% of the bill', () => {
  const r = run({});
  assert.equal(r.items[4].value, '1.5 ton inverter AC (average draw): Rs 15,840 a month (59%)');
  assert.deepEqual(r.table.rows[0], ['Ceiling fan × 3', '80', '12', '86.4', '5,184']);
  assert.equal(r.bars.length, 5);
});

test('one 100 W bulb for 10 hours a day over 31 days at Rs 45 = 31 units = Rs 1,395', () => {
  const c = costs(readRows([{ name: 'Bulb', watts: '100', qty: '', hours: '10' }]), 31, 45);
  assert.equal(c.kwhMonth, 31);
  assert.equal(c.costMonth, 1395);
  assert.equal(c.rows[0].qty, 1); // blank "how many" means one
  assert.equal(run({ items: [{ name: 'Bulb', watts: '100', qty: '1', hours: '10' }], rate: '45', days: '31' }).items[0].value, 'Rs 1,395');
});

test('blank rows are skipped; a free rate gives Rs 0.00', () => {
  assert.equal(readRows([{ name: '', watts: '', qty: '', hours: '' }, { name: 'Fan', watts: '80', qty: '1', hours: '1' }]).length, 1);
  assert.equal(run({ rate: '0' }).items[0].value, 'Rs 0.00');
});

test('refuses no appliances, text watts, more than 24 hours, half appliances, odd days and no use', () => {
  assert.throws(() => run({ items: [] }), /at least one appliance/);
  assert.throws(() => run({ items: [{ name: 'Fan', watts: 'eighty', qty: '1', hours: '5' }] }), /valid number for Watts in row 1/);
  assert.throws(() => run({ items: [{ name: 'Fan', watts: '80', qty: '1', hours: '25' }] }), /at most 24/);
  assert.throws(() => run({ items: [{ name: 'Fan', watts: '80', qty: '1.5', hours: '5' }] }), /whole number/);
  assert.throws(() => run({ items: [{ name: 'Fan', watts: '80', qty: '1', hours: '0' }] }), /no electricity/);
  assert.throws(() => run({ days: '32' }), /at most 31/);
  assert.throws(() => run({ rate: '-5' }), /at least 0/);
});
