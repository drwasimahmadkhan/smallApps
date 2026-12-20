const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const base = { cash: 0, business: 0, receivables: 0, investments: 0, gold: 0, goldUnit: 'gram', goldRate: 100, silver: 0, silverUnit: 'gram', silverRate: 1, debts: 0, standard: 'silver' };
const form = { cash: '200,000', business: '0', receivables: '0', investments: '0', gold: '2', goldUnit: 'tola', goldRate: '30,000', silver: '0', silverUnit: 'tola', silverRate: '350', debts: '0', standard: 'silver', goldRateUnit: 'gram', silverRateUnit: 'gram' };

test('2.5% when above nisab', () => {
  const r = app.calc({ ...base, cash: 100000 });
  assert.equal(r.due, 2500); assert.equal(r.eligible, true);
});
test('nothing due below nisab', () => {
  const r = app.calc({ ...base, cash: 600 }); // silver nisab = 612.36
  assert.equal(r.due, 0); assert.equal(r.eligible, false);
});
test('tola converts to grams (1 tola = 11.6638 g) and debts are deducted', () => {
  const r = app.calc({ ...base, gold: 1, goldUnit: 'tola', debts: 66.38 });
  assert.ok(Math.abs(r.net - 1100) < 1e-6);
});
test('gold standard nisab is 87.48 g', () => {
  const r = app.calc({ ...base, standard: 'gold', cash: 8000 });
  assert.ok(Math.abs(r.nisab - 8748) < 1e-9); assert.equal(r.due, 0);
});
test('defaults by hand: 200,000 cash + 2 tola gold at 30,000/g = 899,828, zakat 22,495.70', () => {
  const r = app.spec.compute(form);
  assert.equal(r.items[0].value, '22,495.70');
  assert.equal(r.items[1].value, '899,828.00');
  assert.equal(r.items[2].value, '214,326.00'); // 612.36 g x 350
  assert.equal(r.items[3].value, 'Yes');
});
test('debts larger than assets leave nothing due, blanks count as zero', () => {
  const r = app.spec.compute({ ...form, gold: '', debts: '500,000' });
  assert.equal(r.items[0].value, '0.00');
  assert.equal(r.items[1].value, '0.00');
});
test('rejects negative, non-numeric and missing nisab price', () => {
  assert.throws(() => app.spec.compute({ ...form, cash: '-5' }), /at least 0/);
  assert.throws(() => app.spec.compute({ ...form, gold: 'two' }), /valid number/);
  assert.throws(() => app.spec.compute({ ...form, silverRate: '0' }), /silver price/);
});

test('re-audit: defaults priced per tola by hand: 2 tola x 350,000 = 700,000 + 200,000 cash = 900,000, zakat 22,500; nisab 612.36 g x (4,000 / 11.6638) = 210,003.60', () => {
  const d = Object.fromEntries(app.spec.inputs.map(i => [i.id, i.value]));
  const r = app.spec.compute(d);
  assert.equal(r.items[0].value, '22,500.00');
  assert.equal(r.items[1].value, '900,000.00');
  assert.equal(r.items[2].value, '210,003.60');
  // the gold nisab of 7.5 tola at 350,000 per tola: 87.48 g x 350,000 / 11.6638 = 2,625,045.01
  assert.equal(app.spec.compute({ ...d, standard: 'gold' }).items[2].value, '2,625,045.01');
});
test('re-audit: gold or silver owned with no price is refused instead of silently counted as zero', () => {
  assert.throws(() => app.spec.compute({ ...form, goldRate: '0' }), /gold price so your gold can be valued/);
  assert.throws(() => app.spec.compute({ ...form, silver: '10', silverRate: '' , standard: 'gold' }), /silver price so your silver/);
  assert.throws(() => app.spec.compute({ ...form, goldRateUnit: 'ounce' }), /per tola or per gram/);
});
