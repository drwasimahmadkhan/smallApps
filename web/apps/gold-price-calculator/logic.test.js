const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');

const base = { weight: '2', unit: 'tola', karat: '22', rate: '250,000', rateBasis: 'tola', making: '10', makingBasis: 'pct' };

test('hand-checked: 2 tola of 22K at 250,000 per tola (24K) with 10% making', () => {
  // pure gold = 2 x 22/24 = 1.8333 tola -> 458,333.33; 10% making = 45,833.33; total 504,166.67
  const r = app.spec.compute(base);
  assert.equal(r.items[0].value, '504,166.67');
  assert.equal(r.items[1].value, '458,333.33');
  assert.equal(r.items[2].value, '45,833.33');
  // 22K rate per tola = 250,000 x 22/24 = 229,166.67
  assert.match(r.items[5].value, /^229,166\.67 per tola/);
});

test('rate per 10 grams with making charged per gram', () => {
  // 10 g of 24K at 200,000 per 10 g = 200,000; making 500 x 10 g = 5,000
  const r = app.spec.compute({ weight: '10', unit: 'gram', karat: '24', rate: '200000', rateBasis: 'g10', making: '500', makingBasis: 'gram' });
  assert.equal(r.items[0].value, '205,000.00');
  assert.equal(r.items[2].value, '5,000.00');
  assert.equal(r.table.rows.length, 8);
});

test('ratti and masha conversions follow 1 tola = 12 masha = 96 ratti', () => {
  assert.equal(app.tolaMashaRatti(app.TOLA_G * 1.5), '1 tola 6 masha 0 ratti');
  assert.equal(app.tolaMashaRatti(app.TOLA_G / 12 * 3 + app.TOLA_G / 96 * 4), '0 tola 3 masha 4 ratti');
  // 1 ratti of 18K at 20,000 per gram of 24K: 0.1214980 g x 0.75 x 20,000 = 1,822.47
  const r = app.spec.compute({ weight: '1', unit: 'ratti', karat: '18', rate: '20000', rateBasis: 'gram', making: '0', makingBasis: 'none' });
  assert.equal(r.items[0].value, '1,822.47');
});

test('making per tola and fixed making charges', () => {
  const a = app.spec.compute({ ...base, karat: '24', making: '5000', makingBasis: 'tola' });
  assert.equal(a.items[2].value, '10,000.00');
  assert.equal(a.items[0].value, '510,000.00');
  const b = app.spec.compute({ ...base, karat: '24', making: '7,500', makingBasis: 'fixed' });
  assert.equal(b.items[0].value, '507,500.00');
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => app.spec.compute({ ...base, weight: 'abc' }), /valid number for Weight/);
  assert.throws(() => app.spec.compute({ ...base, weight: '0x10' }), /valid number/);
  assert.throws(() => app.spec.compute({ ...base, weight: '-1' }), /greater than 0/);
  assert.throws(() => app.spec.compute({ ...base, karat: '23' }), /karat/);
  assert.throws(() => app.spec.compute({ ...base, making: '150' }), /at most 100/);
  assert.throws(() => app.spec.compute({ ...base, rate: '0' }), /greater than 0/);
});
