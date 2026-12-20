const test = require('node:test');
const assert = require('node:assert/strict');
const { fromPrice, priceForMargin, spec } = require('./logic.js');

test('cost 800, price 1,000: margin 20%, markup 25%', () => {
  const r = fromPrice(800, 1000);
  assert.equal(r.margin, 0.2); assert.equal(r.markup, 0.25); assert.equal(r.profit, 200);
});
test('price for a 25% margin on 750 is 1,000', () => { assert.equal(priceForMargin(750, 0.25), 1000); });
test('margin mode: 25% margin on 800 = 1,066.67 (markup 33.33%)', () => {
  const r = spec.compute({ mode: 'margin', cost: '800', pct: '25', price: '', tax: '0' });
  assert.equal(r.items[0].value, '1,066.67');
  assert.equal(r.items[2].value, '25.00%');
  assert.equal(r.items[3].value, '33.33%');
});
test('markup mode with 18% tax', () => {
  const r = spec.compute({ mode: 'markup', cost: '800', pct: '25', price: '', tax: '18' });
  assert.equal(r.items[0].value, '1,000.00'); assert.equal(r.items[4].value, '1,180.00');
});
test('selling below cost shows a loss and negative margin', () => {
  const r = spec.compute({ mode: 'price', cost: '1000', price: '800', pct: '', tax: '' });
  assert.equal(r.items[1].label, 'Loss'); assert.equal(r.items[2].value, '-25.00%');
});
test('rejects impossible margins and bad input', () => {
  assert.throws(() => priceForMargin(1, 1), /below 100%/);
  assert.throws(() => spec.compute({ mode: 'markup', cost: '800', pct: '-100', price: '', tax: '' }), /zero or less/);
  assert.throws(() => spec.compute({ mode: 'price', cost: '800', price: '1000', pct: '', tax: 'x' }), /valid number/);
  assert.throws(() => spec.compute({ mode: 'price', cost: '-1', price: '1000', pct: '', tax: '' }), /at least 0/);
});
test('re-audit: 40% markup on Rs 1,200 with 17% GST, and edge cases by hand', () => {
  // price = 1,200 × 1.4 = 1,680; profit 480; margin 480 / 1,680 = 28.57%; with tax 1,680 × 1.17 = 1,965.60
  const r = spec.compute({ mode: 'markup', cost: '1200', pct: '40', price: '', tax: '17' });
  assert.deepEqual(r.items.map(i => i.value), ['1,680.00', '480.00', '28.57%', '40.00%', '1,965.60']);
  // free stock: every rupee is profit, markup has no meaning
  const z = spec.compute({ mode: 'price', cost: '0', price: '500', pct: '', tax: '' });
  assert.equal(z.items[2].value, '100.00%'); assert.equal(z.items[3].value, 'n/a');
  // break-even
  const b = spec.compute({ mode: 'price', cost: '100', price: '100', pct: '', tax: '' });
  assert.equal(b.items[1].label, 'Profit'); assert.equal(b.items[2].value, '0.00%');
  assert.throws(() => spec.compute({ mode: 'margin', cost: '800', pct: '100', price: '', tax: '' }), /at most 99.99/);
  assert.throws(() => spec.compute({ mode: 'margin', cost: '0', pct: '20', price: '', tax: '' }), /zero or less/);
  assert.throws(() => spec.compute({ mode: 'other', cost: '1', price: '2', pct: '', tax: '' }), /Choose/);
});
