const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, parseSlabs, slabCharge } = require('./logic.js');
const defaults = {};
for (const i of spec.inputs) defaults[i.id] = JSON.parse(JSON.stringify(i.value));
const run = v => spec.compute(Object.assign({}, defaults, v));
const item = (r, label) => (r.items.find(i => i.label === label) || {}).value;

test('defaults by hand: 0.3×3×30 + 1×1×30 + 0.25×4×30 = 87 m³ = 0.87 hm³ = 3.045 MMBtu at Rs 600', () => {
  const r = run({});
  assert.equal(item(r, 'Gas used (appliance estimate)'), '87 m³ = 0.87 hm³ = 3.045 MMBtu');
  assert.equal(item(r, 'Slab'), '0.5 to 1 hm³ at Rs 600 per MMBtu');
  assert.equal(item(r, 'Gas charge'), 'Rs 1,827.00');                 // 3.045 × 600
  assert.equal(item(r, 'Fixed charges + tax'), 'Rs 40.00 + Rs 336.06'); // 18% of 1,867
  assert.equal(r.items[0].value, 'Rs 2,203.06');
  assert.equal(item(r, 'Room before the next slab'), '13 m³ more this month');
  assert.deepEqual(r.table.rows[0], ['Geyser', '30', '34.5%', 'Rs 630.00']); // 30 / 87 of 1,827 (tie with heater keeps order)
});

test('stepped slabs: 0.25 at 200 + 0.25 at 300 + 0.37 at 600 (× 3.5 MMBtu) = 175 + 262.5 + 777 = 1,214.50', () => {
  const r = run({ mode: 'stepped' });
  assert.equal(item(r, 'Gas charge'), 'Rs 1,214.50');
  const c = slabCharge(0.87, parseSlabs('0.25: 200\n0.5: 300\n1: 600\nabove: 900'), 'stepped', 3.5);
  assert.equal(c.parts.length, 3);
});

test('meter readings replace the estimate; rates per hm³ skip the heat value', () => {
  // 12,345 - 12,210 = 135 m³ = 1.35 hm³ -> slab 1 to 2 at Rs 1,200 per hm³ = 1,620; no fixed, no tax
  const r = run({ prev: '12,210', curr: '12345', unit: 'hm3', fixed: '0', tax: '0' });
  assert.equal(item(r, 'Gas used (meter readings)'), '135 m³ = 1.35 hm³');
  assert.equal(r.items[0].value, 'Rs 1,620.00');
  assert.equal(item(r, 'Your appliance estimate'), '87 m³ (less than the meter by 48 m³)');
  // a big bill uses lakh grouping: 1,000 m³ = 10 hm³ x 3.5 x 3,500
  assert.equal(run({ prev: '0', curr: '1000', fixed: '0', tax: '0' }).items[0].value, 'Rs 1,22,500.00');
});

test('zero use and an empty appliance list with meter readings', () => {
  const r = run({ apps: [], prev: '500', curr: '500', tax: '0' });
  assert.equal(r.items[0].value, 'Rs 40.00');
  assert.equal(r.table, undefined);
  assert.equal(item(r, 'Slab'), '0 to 0.25 hm³ at Rs 200 per MMBtu');
});

test('refuses bad slabs, readings and appliances with a friendly message', () => {
  assert.throws(() => run({ slabs: '1: 100\n0.5: 200' }), /must rise/);
  assert.throws(() => run({ slabs: 'cheap' }), /should look like/);
  assert.throws(() => run({ slabs: '0.5: 300' }), /above your last slab/);
  assert.throws(() => run({ prev: '100', curr: '50' }), /lower than the previous/);
  assert.throws(() => run({ prev: '100' }), /Fill both meter readings/);
  assert.throws(() => run({ apps: [{ name: 'Stove', rate: 'a lot', hours: '2' }] }), /valid number for Stove gas use/);
  assert.throws(() => run({ apps: [{ name: 'Stove', rate: '0.3', hours: '25' }] }), /at most 24/);
  assert.throws(() => run({ apps: [] }), /Add your gas appliances/);
  assert.throws(() => run({ tax: '-1' }), /at least 0/);
});
