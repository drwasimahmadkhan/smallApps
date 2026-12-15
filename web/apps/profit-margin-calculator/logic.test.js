const test = require('node:test');
const assert = require('node:assert/strict');
const { fromPrice, priceForMargin, spec } = require('./logic.js');
test('margin vs markup', () => { const r = fromPrice(800, 1000); assert.equal(r.margin, 0.2); assert.equal(r.markup, 0.25); });
test('price for margin', () => { assert.equal(priceForMargin(750, 0.25), 1000); assert.throws(() => priceForMargin(1, 1)); });
test('markup mode', () => { const r = spec.compute({ mode: 'markup', cost: '800', pct: '25', price: '', tax: '18' }); assert.equal(r.items[0].value, '1,000.00'); assert.equal(r.items[4].value, '1,180.00'); });
