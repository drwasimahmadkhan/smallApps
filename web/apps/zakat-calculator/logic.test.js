const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const base = { cash: 0, business: 0, receivables: 0, investments: 0, gold: 0, goldUnit: 'gram', goldRate: 100, silver: 0, silverUnit: 'gram', silverRate: 1, debts: 0, standard: 'silver' };
test('2.5% when above nisab', () => {
  const r = app.calc({ ...base, cash: 100000 });
  assert.equal(r.due, 2500); assert.equal(r.eligible, true);
});
test('nothing due below nisab', () => {
  const r = app.calc({ ...base, cash: 600 }); // silver nisab = 612.36
  assert.equal(r.due, 0); assert.equal(r.eligible, false);
});
test('tola converts to grams and debts are deducted', () => {
  const r = app.calc({ ...base, gold: 1, goldUnit: 'tola', debts: 66.38 });
  assert.ok(Math.abs(r.net - 1100) < 1e-6);
});
test('gold standard nisab', () => {
  const r = app.calc({ ...base, standard: 'gold', cash: 8000 });
  assert.ok(Math.abs(r.nisab - 8748) < 1e-9); assert.equal(r.due, 0);
});
