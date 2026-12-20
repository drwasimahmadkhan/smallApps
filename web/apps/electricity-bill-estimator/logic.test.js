const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, energyCharge, parseSlabs } = require('./logic.js');
const SLABS = [{ upto: '100', rate: '22' }, { upto: '200', rate: '28' }, { upto: '300', rate: '33' }, { upto: '', rate: '50' }];
const run = o => spec.compute(Object.assign({ units: '250', slabs: SLABS, method: 'stepped', fpa: '0', fixed: '0', duty: '0', gst: '0', other: '0' }, o));

test('stepped slabs: 250 units = 100 x 22 + 100 x 28 + 50 x 33 = Rs 6,650', () => {
  const r = run({});
  assert.equal(r.items[0].value, 'Rs 6,650.00');
  assert.deepEqual(r.table.rows, [['1–100', '100', '22', '2,200.00'], ['101–200', '100', '28', '2,800.00'], ['201–300', '50', '33', '1,650.00']]);
  assert.equal(r.items[7].value, 'Rs 26.60'); // 6650 / 250
});

test('single-rate method: all 250 units at the 201-300 rate = 250 x 33 = Rs 8,250', () => {
  const r = run({ method: 'single' });
  assert.equal(r.items[1].value, 'Rs 8,250.00');
  assert.deepEqual(r.table.rows, [['201–300', '250', '33', '8,250.00']]);
});

test('slab edges: 100 units stay in slab 1, 101 units cross into slab 2', () => {
  const s = parseSlabs(SLABS);
  assert.equal(energyCharge(100, s, 'stepped').total, 2200);
  assert.equal(energyCharge(100, s, 'single').total, 2200);
  assert.equal(energyCharge(101, s, 'stepped').total, 2228); // 2200 + 1 x 28
  assert.equal(energyCharge(101, s, 'single').total, 2828); // 101 x 28
  assert.equal(energyCharge(450, s, 'stepped').total, 15800); // 2200 + 2800 + 3300 + 150 x 50 (7500)
});

test('taxes and charges: 250 units, 10% sales tax = 6,650 + 665 = Rs 7,315; negative adjustment lowers the bill', () => {
  assert.equal(run({ gst: '10' }).items[0].value, 'Rs 7,315.00');
  const r = run({ units: '100', fpa: '-2', fixed: '75', other: '35' });
  // 2,200 - 200 + 75 = 2,075 before tax, plus 35 untaxed fee
  assert.equal(r.items[0].value, 'Rs 2,110.00');
  assert.equal(r.items[2].value, 'Rs -200.00');
  // duty 2% of (2,000 + 0) = 40, then 10% tax on 2,040 = 204
  const d = run({ units: '100', duty: '2', gst: '10', fpa: '-2' });
  assert.equal(d.items[4].value, 'Rs 40.00');
  assert.equal(d.items[0].value, 'Rs 2,244.00');
});

test('zero units shows fixed charge only and no per-unit average', () => {
  const r = run({ units: '0', fixed: '150' });
  assert.equal(r.items[0].value, 'Rs 150.00');
  assert.match(r.items[7].value, /no units/);
});

test('refuses bad input with friendly messages', () => {
  assert.throws(() => run({ units: 'abc' }), /plain number for Units used/);
  assert.throws(() => run({ units: '0x10' }), /plain number/);
  assert.throws(() => run({ units: '-5' }), /at least 0/);
  assert.throws(() => run({ slabs: [{ upto: '200', rate: '20' }, { upto: '100', rate: '25' }] }), /more than the slab before/);
  assert.throws(() => run({ slabs: [{ upto: '', rate: '20' }, { upto: '300', rate: '25' }] }), /only the last slab/);
  assert.throws(() => run({ units: '500', slabs: [{ upto: '300', rate: '25' }] }), /above your last slab/);
  assert.throws(() => run({ slabs: [] }), /at least one tariff slab/);
  assert.throws(() => run({ units: '100', fpa: '-30' }), /negative/);
});
