const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const boxes = [{ name: 'A', l: '50', w: '40', h: '30', kg: '8', qty: '2' }, { name: 'B', l: '30', w: '20', h: '15', kg: '3', qty: '1' }];
const base = { boxes, unit: 'cm', divisor: '5000', round: '0.5', compare: 'box' };

test('hand example per box: A 60,000/5000 = 12 kg (x2), B 1.8 kg but 3 kg actual -> 27 kg', () => {
  const r = app.spec.compute(base);
  assert.equal(r.items[0].value, '27 kg (59.52 lb)');
  assert.equal(r.items[1].value, '25.8 kg');
  assert.equal(r.items[2].value, '19 kg');
  assert.equal(r.items[4].value, '0.129 m³ in 3 pieces');
  assert.deepEqual(r.table.rows[1], ['B', '30 × 20 × 15 cm', '3 kg', '1.8 kg', '3 kg', '1']);
});
test('whole shipment: higher of 25.8 and 19 = 25.8, rounded to 26 (or 26 in 1 kg steps, 25.8 unrounded)', () => {
  assert.equal(app.weigh({ ...base, compare: 'shipment' }).chargeable, 26);
  assert.equal(app.weigh({ ...base, compare: 'shipment', round: '1' }).chargeable, 26);
  assert.ok(Math.abs(app.weigh({ ...base, compare: 'shipment', round: 'none' }).chargeable - 25.8) < 1e-9);
});
test('inches: 20 x 16 x 12 in = 62,926.3 cm³ / 5000 = 12.585 kg', () => {
  const r = app.weigh({ ...base, unit: 'in', round: 'none', boxes: [{ name: 'X', l: '20', w: '16', h: '12', kg: '5', qty: '' }] });
  assert.ok(Math.abs(r.totalVol - 12.58526) < 1e-4);
  assert.equal(r.list[0].qty, 1);
});
test('divisor 6000 and an exact half-kilo is not rounded up', () => {
  const r = app.weigh({ ...base, divisor: '6000', boxes: [{ name: 'Y', l: '30', w: '20', h: '10', kg: '0.5', qty: '1' }] }); // 6000/6000 = 1 kg
  assert.equal(r.chargeable, 1);
  assert.equal(app.spec.compute({ ...base, divisor: '6000', boxes: [{ name: 'Y', l: '30', w: '20', h: '10', kg: '0.5', qty: '1' }] }).items[3].value, 'Size (volumetric weight is higher)');
});
test('refuses bad input with a friendly message', () => {
  assert.throws(() => app.spec.compute({ ...base, boxes: [] }), /at least one box/);
  assert.throws(() => app.spec.compute({ ...base, boxes: [{ l: '10', w: 'ten', h: '10', kg: '1' }] }), /valid number for box 1 width/);
  assert.throws(() => app.spec.compute({ ...base, boxes: [{ l: '10', w: '10', h: '0', kg: '1' }] }), /greater than 0/);
  assert.throws(() => app.spec.compute({ ...base, boxes: [{ l: '10', w: '10', h: '10', kg: '1', qty: '2.5' }] }), /whole number/);
  assert.throws(() => app.spec.compute({ ...base, unit: 'mm' }), /valid unit/);
  assert.throws(() => app.spec.compute({ ...base, divisor: '139' }), /valid divisor/);
});
