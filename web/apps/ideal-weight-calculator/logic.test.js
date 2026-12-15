const test = require('node:test');
const assert = require('node:assert/strict');
const { range, heightCm, formulas } = require('./logic.js');
test('range at 170 cm', () => { const [lo, hi] = range(170, false); assert.ok(Math.abs(lo - 53.465) < 1e-3 && Math.abs(hi - 71.961) < 1e-3); assert.ok(range(170, true)[1] < hi); });
test('feet inches', () => { assert.ok(Math.abs(heightCm({ unit: 'ftin', feet: '5', inches: '7' }) - 170.18) < 1e-9); assert.throws(() => heightCm({ unit: 'ftin', feet: '5', inches: '12' })); });
test('devine', () => { assert.ok(Math.abs(formulas(152.4, 'male').Devine - 50) < 1e-9); });
