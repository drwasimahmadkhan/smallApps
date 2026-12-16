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
