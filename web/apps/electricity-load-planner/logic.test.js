const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const base = o => Object.assign({ list: JSON.parse(JSON.stringify(app.spec.inputs[0].value)), limit: '5', margin: '10', volts: '230' }, o);

test('defaults by hand: 5,890 W in all; 4,500 W usable; turn 1 = 640 + 750 + 1,800 + 1,000 = 4,190 W', () => {
  const r = app.spec.compute(base());
  assert.equal(r.items[0].value, '5.89 kW (25.6 A) against a 5.00 kW limit');
  assert.equal(r.items[1].value, '4.50 kW');
  assert.equal(r.items[2].value, 'Refrigerator, Ceiling fan, LED light, Water pump, AC 1.5 ton (non-inverter), Iron = 4.19 kW, 0.31 kW spare');
  assert.equal(r.items[3].value, 'Washing machine, Microwave (with the must-run items) = 2.34 kW');
  // 4,190 W running + AC starting at 3 x 1,800 adds 3,600 W = 7,790 W
  assert.match(r.items[4].value, /^up to 7\.79 kW/);
  assert.deepEqual(r.table.rows.map(x => x[5]), ['Every turn', 'Every turn', 'Every turn', '1', '1', '1', '2', '2']);
});

test('everything fits under a bigger limit, with no surge warning', () => {
  const r = app.spec.compute(base({ limit: '10', margin: '0' }));
  assert.equal(r.items[0].value, '5.89 kW (25.6 A) against a 10.00 kW limit: fits');
  assert.equal(r.items[2].value.endsWith('= 5.89 kW, 4.11 kW spare'), true);
  assert.equal(r.items.length, 3);
});

test('must-run items over the limit, and an appliance too big for any turn', () => {
  const over = app.spec.compute({ limit: '1', margin: '0', volts: '', list: [{ name: 'Heater', watts: '1500', qty: '1', kind: 'plain', need: 'must' }] });
  assert.equal(over.items[2].value, '1.50 kW: over the usable load by 0.50 kW. Move some to "If load allows".');
  const big = app.spec.compute({ limit: '2', margin: '0', volts: '230', list: [{ name: 'Fan', watts: '100', qty: '2', need: 'must' }, { name: 'Oven', watts: '2000', need: 'want' }] });
  assert.equal(big.items[3].value, 'Oven (2.00 kW)');
  assert.equal(big.table.rows[1][5], 'Too big');
});

test('refuses bad watts, quantities, types and limits with a clear message', () => {
  const one = o => base({ list: [Object.assign({ name: 'Fan', watts: '80', qty: '1', kind: 'plain', need: 'must' }, o)] });
  assert.throws(() => app.spec.compute(one({ watts: '0' })), /greater than 0/);
  assert.throws(() => app.spec.compute(one({ watts: '80W' })), /valid number for watts for Fan/);
  assert.throws(() => app.spec.compute(one({ qty: '1.5' })), /whole number/);
  assert.throws(() => app.spec.compute(one({ kind: 'nuclear' })), /Choose a valid type for Fan/);
  assert.throws(() => app.spec.compute(base({ limit: '' })), /valid number for the load limit/);
  assert.throws(() => app.spec.compute(base({ margin: '80' })), /at most 50/);
  assert.throws(() => app.spec.compute(base({ list: [] })), /at least one appliance/);
});
