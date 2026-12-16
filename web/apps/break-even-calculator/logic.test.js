const test = require('node:test');
const assert = require('node:assert/strict');
const { breakEven, spec } = require('./logic.js');
test('units', () => { assert.equal(breakEven(1000, 30, 20).units, 100); assert.equal(breakEven(1000, 30, 20, 500).units, 150); });
test('rounds up', () => { const r = spec.compute({ fixed: '1000', price: '30', variable: '23', target: '', expected: '100' }); assert.equal(r.items[0].value, '143'); assert.match(r.items[3].label, /Loss/); });
test('no margin', () => assert.throws(() => breakEven(1, 10, 10), /higher/));
