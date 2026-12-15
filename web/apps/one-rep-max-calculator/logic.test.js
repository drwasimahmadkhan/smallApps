const test = require('node:test');
const assert = require('node:assert/strict');
const { epley, brzycki, roundTo, spec } = require('./logic.js');
test('formulas', () => { assert.ok(Math.abs(epley(100, 10) - 133.333) < 1e-3); assert.equal(brzycki(100, 1), 100); assert.equal(epley(100, 1), 100); assert.equal(roundTo(91.3, 2.5), 92.5); });
test('rejects too many reps', () => { assert.throws(() => spec.compute({ w: '50', r: '20', unit: 'kg', step: '2.5' })); });
