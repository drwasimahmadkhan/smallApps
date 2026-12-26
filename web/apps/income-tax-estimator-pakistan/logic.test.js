const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, readSlabs, slabTax, EXAMPLE_SLABS } = require('./logic.js');
// Tax year 2026 (Finance Act 2025), kept to test the sums with a surcharge.
const SLABS_2026 = [{ over: '0', rate: '0' }, { over: '600,000', rate: '1' }, { over: '1,200,000', rate: '11' }, { over: '2,200,000', rate: '23' }, { over: '3,200,000', rate: '30' }, { over: '4,100,000', rate: '35' }];
const form = { salary: '150,000', period: 'month', bonus: '0', surcharge: '9', surchargeOver: '10,000,000', slabs: SLABS_2026 };
const slabs = readSlabs(SLABS_2026);

test('tax year 2027: every slab starts at the fixed amount of the Finance Act 2026 table', () => {
  const now = readSlabs(EXAMPLE_SLABS);
  for (const [income, tax] of [[600000, 0], [1200000, 6000], [2200000, 116000], [3200000, 316000], [4100000, 541000], [5600000, 976000], [7000000, 1424000], [8000000, 1774000]]) {
    assert.equal(Math.round(slabTax(income, now).tax), tax, String(income));
  }
});

test('the form starts with tax year 2027 and no surcharge: Rs 400,000 a month pays 744,000 a year', () => {
  const v = {}; spec.inputs.forEach(i => { v[i.id] = i.value; });
  const r = spec.compute({ ...v, salary: '400,000' }); // 4.8m: 541,000 + 29% of 700,000 = 744,000
  assert.equal(r.items[1].value, 'Rs 744,000');
  assert.equal(r.items[0].value, 'Rs 62,000');
  const rich = spec.compute({ ...v, salary: '12,000,000', period: 'year' }); // 1,424,000 + 35% of 5m, no surcharge
  assert.equal(rich.items[1].value, 'Rs 3,174,000');
  assert.ok(!rich.items.some(i => /Surcharge/.test(i.label)));
});

test('slab boundaries match the fixed amounts in the Finance Act table', () => {
  // FBR table: 6,000 at 1.2m, 116,000 at 2.2m, 346,000 at 3.2m, 616,000 at 4.1m
  assert.equal(slabTax(600000, slabs).tax, 0);
  assert.equal(slabTax(1200000, slabs).tax, 6000);
  assert.equal(Math.round(slabTax(2200000, slabs).tax), 116000);
  assert.equal(Math.round(slabTax(3200000, slabs).tax), 346000);
  assert.equal(Math.round(slabTax(4100000, slabs).tax), 616000);
});

test('Rs 150,000 a month: 1.8m a year, 6,000 + 11% of 600,000 = 72,000 a year, 6,000 a month', () => {
  const r = spec.compute(form);
  assert.equal(r.items[0].value, 'Rs 6,000');
  assert.equal(r.items[1].value, 'Rs 72,000');
  assert.equal(r.items[2].value, 'Rs 1,800,000');
  assert.equal(r.items[3].value, '4.00%');
  assert.equal(r.items[4].value, 'Rs 144,000');
  assert.deepEqual(r.table.rows[2], ['1,200,000 to 2,200,000', '11%', '600,000', '66,000']);
});

test('12m a year pays the 9% surcharge: 616,000 + 35% of 7.9m = 3,381,000, +304,290', () => {
  const r = spec.compute({ ...form, salary: '12,000,000', period: 'year' });
  assert.equal(r.items[1].value, 'Rs 3,685,290');
  assert.equal(r.items[2].label, 'Surcharge (9% of tax)');
  assert.equal(r.items[2].value, 'Rs 304,290');
});

test('bonus is added to yearly income; zero salary pays nothing', () => {
  const r = spec.compute({ ...form, salary: '50,000', bonus: '100,000' }); // 700,000: 1% of 100,000
  assert.equal(r.items[1].value, 'Rs 1,000');
  const z = spec.compute({ ...form, salary: '0' });
  assert.equal(z.items[1].value, 'Rs 0');
  assert.equal(z.items[3].value, '0.00%');
});

test('edited slabs: blank rows skipped, missing 0 row means tax-free below the first slab', () => {
  const s = readSlabs([{ over: '500000', rate: '10' }, { over: '', rate: '' }]);
  assert.equal(slabTax(800000, s).tax, 30000);
});

test('refuses bad input with friendly messages', () => {
  assert.throws(() => spec.compute({ ...form, salary: 'lots' }), /valid number for Taxable salary/);
  assert.throws(() => spec.compute({ ...form, salary: '-5' }), /at least 0/);
  assert.throws(() => spec.compute({ ...form, period: 'week' }), /salary period/);
  assert.throws(() => spec.compute({ ...form, slabs: [{ over: '100', rate: '5' }, { over: '50', rate: '10' }] }), /lowest to highest/);
  assert.throws(() => spec.compute({ ...form, slabs: [{ over: '100', rate: '150' }] }), /at most 100/);
  assert.throws(() => spec.compute({ ...form, slabs: [] }), /at least one tax slab/);
});
