const test = require('node:test');
const assert = require('node:assert/strict');
const { loan, spec } = require('./logic.js');
test('emi', () => { const r = loan(1200000, 200000, 0, 12, 12); assert.ok(Math.abs(r.emi - 88848.79) < 0.01); });
test('zero rate', () => { assert.equal(loan(1200, 0, 0, 0, 12).emi, 100); });
test('covered by down payment', () => { assert.throws(() => loan(100, 60, 40, 10, 12), /cover/); assert.throws(() => spec.compute({ price: '100', down: '120', downType: 'pct', rate: '1', years: '1' }), /100 or less/); });
