const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, size, readLoads } = require('./logic.js');
const defaults = () => JSON.parse(JSON.stringify(spec.inputs[0].value));
const base = { sun: '5.5', panel: '550', loss: '20', battery: 'lithium', volts: '24' };
const run = o => spec.compute(Object.assign({ loads: defaults() }, base, o));

// Hand working for the default list:
// day Wh = fans 240x8 + fridge 70x12 + TV 100x2 + pump 750x0.5 = 1,920 + 840 + 200 + 375 = 3,335
// night Wh = fans 1,920 + bulbs 72x6 = 432 + fridge 840 + TV 300 = 3,492
// lithium: panels make (3,335 + 3,492/0.95) / 0.8 = 8,763 Wh; / 5.5 h = 1,593 W; / 550 W = 2.9, so 3 panels.
// battery 3,492 / (0.9 x 0.92) = 4,217 Wh = 175.7 Ah at 24 V; inverter 1,232 W x 1.25 = 1.54 kW.
test('default home on lithium: 3 x 550 W panels, 4.22 kWh battery, 1.54 kW inverter', () => {
  const r = run({});
  assert.equal(r.items[0].value, '3 × 550 W (1.65 kW)');
  assert.equal(r.items[1].value, '4.22 kWh = 176 Ah at 24 V (e.g. 2 × 24 V 100 Ah packs)');
  assert.equal(r.items[2].value, 'at least 1.54 kW');
  assert.equal(r.items[3].value, '6.83 kWh (day 3.34, night 3.49)');
  assert.equal(r.items[4].value, '8.76 kWh per day');
});

test('lead-acid: (3,335 + 3,492/0.8)/0.8/5.5/550 = 3.18 so 4 panels; battery 3,492/(0.5 x 0.92) = 7.59 kWh = 316 Ah = 4 x 12 V 200 Ah', () => {
  const r = run({ battery: 'lead' });
  assert.equal(r.items[0].value, '4 × 550 W (2.20 kW)');
  assert.equal(r.items[1].value, '7.59 kWh = 316 Ah at 24 V (e.g. 4 × 12 V 200 Ah batteries)');
});

test('daytime-only load needs no battery; blank rows are skipped', () => {
  const loads = readLoads([{ name: 'Pump', watts: '1000', qty: '1', day: '2', night: '0' }, { name: '', watts: '', qty: '', day: '', night: '' }]);
  assert.equal(loads.length, 1);
  const s = size(loads, 5, 500, 0, 'lithium', 24);
  assert.equal(s.panels, 1); // 2,000 Wh / 5 h = 400 W
  assert.equal(s.batteryWh, 0);
  assert.equal(run({ loads: [{ name: 'Pump', watts: '1000', qty: '1', day: '2', night: '0' }] }).items[1].value, 'None needed (no night use)');
});

test('refuses no appliances, text watts, more than 24 hours, zero sun and unknown batteries', () => {
  assert.throws(() => run({ loads: [] }), /at least one appliance/);
  assert.throws(() => run({ loads: [{ name: 'Fan', watts: 'eighty', qty: '1', day: '1', night: '1' }] }), /valid number for Watts in row 1/);
  assert.throws(() => run({ loads: [{ name: 'Fan', watts: '80', qty: '1', day: '16', night: '10' }] }), /more than 24/);
  assert.throws(() => run({ loads: [{ name: 'Fan', watts: '0', qty: '1', day: '5', night: '0' }] }), /no energy/);
  assert.throws(() => run({ sun: '0' }), /at least 1/);
  assert.throws(() => run({ battery: 'nickel' }), /valid battery type/);
  assert.throws(() => run({ volts: '36' }), /valid battery voltage/);
});
