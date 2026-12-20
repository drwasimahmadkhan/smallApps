const test = require('node:test');
const assert = require('node:assert/strict');
const { fromCost, analyse, spec } = require('./logic.js');

test('25% markup and 20% margin on 800 both give 1,000', () => { assert.equal(fromCost(800, 25, 'markup'), 1000); assert.equal(fromCost(800, 20, 'margin'), 1000); });
test('analyse 800 -> 1,000: markup 25%, margin 20%', () => { const r = analyse(800, 1000); assert.equal(r.markup, 25); assert.equal(r.margin, 20); assert.equal(r.profit, 200); });
test('defaults through compute', () => {
  const r = spec.compute({ mode: 'pct', cost: '800', pct: '25', kind: 'markup', price: '' });
  assert.deepEqual(r.items.map(i => i.value), ['1,000.00', '200.00', '25.00%', '20.00%']);
});
test('40% margin on 600 = 1,000 (markup 66.67%)', () => {
  const r = spec.compute({ mode: 'pct', cost: '600', pct: '40', kind: 'margin', price: '' });
  assert.equal(r.items[0].value, '1,000.00'); assert.equal(r.items[2].value, '66.67%');
});
test('selling below cost shows a loss', () => {
  const r = spec.compute({ mode: 'price', cost: '1000', pct: '', kind: 'markup', price: '800' });
  assert.equal(r.items[1].label, 'Loss'); assert.equal(r.items[1].value, '200.00');
});
test('rejects 100% margin and bad input', () => {
  assert.throws(() => fromCost(1, 100, 'margin'), /below 100/);
  assert.throws(() => spec.compute({ mode: 'pct', cost: 'x', pct: '10', kind: 'markup', price: '' }), /valid number/);
  assert.throws(() => spec.compute({ mode: 'price', cost: '5', pct: '', kind: 'markup', price: '0' }), /greater than 0/);
});
test('re-audit: 30% markup on 1,500 = 1,950, margin 450 / 1,950 = 23.08%', () => {
  const r = spec.compute({ mode: 'pct', cost: '1500', pct: '30', kind: 'markup', price: '' });
  assert.deepEqual(r.items.map(i => i.value), ['1,950.00', '450.00', '30.00%', '23.08%']);
});
test('re-audit: zero cost with a percentage, and an unknown mode, are refused', () => {
  assert.throws(() => spec.compute({ mode: 'pct', cost: '0', pct: '25', kind: 'markup', price: '' }), /greater than 0/);
  assert.throws(() => spec.compute({ mode: 'other', cost: '10', pct: '25', kind: 'markup', price: '' }), /Choose what you know/);
  // a free item sold for 100 is fine in price mode: markup has no meaning, margin 100%
  const r = spec.compute({ mode: 'price', cost: '0', pct: '', kind: 'markup', price: '100' });
  assert.deepEqual(r.items.slice(2).map(i => i.value), ['—', '100.00%']);
});
