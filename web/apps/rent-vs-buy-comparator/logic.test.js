const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, compare } = require('./logic.js');

const flat = { price: 10000000, downPct: 100, loanRate: 0, loanYears: 10, rent: 50000, rentGrowth: 0, growth: 0, upkeepPct: 0, buyCostPct: 0, sellCostPct: 0, invest: 0, stay: 5 };
const S = o => Object.fromEntries(Object.entries(o).map(([k, v]) => [k, String(v)]));

test('cash purchase with nothing changing: renting costs the rent paid (50,000 x 60 = 3,000,000), buying costs 0', () => {
  const r = compare(flat);
  assert.equal(r.last.rentCost, 3000000);
  assert.equal(r.last.buyCost, 0);
  const c = spec.compute(S(flat));
  assert.equal(c.items[0].value, 'Buying is cheaper by Rs 3,000,000');
  assert.equal(c.items[9].value, 'in year 1');
});

test('home value up 10% in one year: buying costs -1,000,000 (a gain), renting 600,000', () => {
  const r = compare({ ...flat, growth: 10, stay: 1 });
  assert.ok(Math.abs(r.last.buyCost + 1000000) < 0.01);
  assert.equal(r.last.rentCost, 600000);
});

test('loan at 0% with fees, by hand over 2 years', () => {
  // price 1,200,000, 20% down = 240,000, loan 960,000 / 120 = 8,000 a month; rent 5,000.
  // after 24 months loan left 768,000; buying + selling costs 2% each = 24,000 + 24,000.
  const r = compare({ ...flat, price: 1200000, downPct: 20, rent: 5000, buyCostPct: 2, sellCostPct: 2, stay: 2 });
  assert.equal(r.emi, 8000);
  assert.equal(r.last.loan, 768000);
  assert.ok(Math.abs(r.last.buyCost - 48000) < 1e-6);    // only the fees are lost
  assert.ok(Math.abs(r.last.rentCost - 120000) < 1e-6);  // 5,000 x 24
  assert.ok(Math.abs(r.last.equity - 408000) < 1e-6);    // 1,176,000 - 768,000
});

test('rent rises once a year and investing the saved cash makes renting win', () => {
  const r = compare({ ...flat, rentGrowth: 10, stay: 2 });
  assert.equal(r.years[0].rentPaid, 600000);
  assert.ok(Math.abs(r.years[1].rentPaid - 1260000) < 1e-6); // 600,000 + 660,000
  const inv = compare({ ...flat, rent: 10000, invest: 12, stay: 1 });
  // renter's 10,000,000 grows 12% to 11,200,000; cost of renting = 10,120,000 - 11,200,000 = -1,080,000
  assert.ok(Math.abs(inv.last.rentCost + 1080000) < 1);
  assert.ok(inv.last.rentCost < inv.last.buyCost);
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => spec.compute(S({ ...flat, price: 'ten lakh' })), /valid number/);
  assert.throws(() => spec.compute(S({ ...flat, downPct: '120' })), /at most 100/);
  assert.throws(() => spec.compute(S({ ...flat, stay: '0' })), /at least 1/);
  assert.throws(() => spec.compute(S({ ...flat, stay: '2.5' })), /whole number/);
});
