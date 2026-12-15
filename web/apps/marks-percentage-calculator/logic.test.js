const test = require('node:test');
const assert = require('node:assert/strict');
const { calc, grade } = require('./logic.js');
test('percentage and grade', () => { const r = calc(935, 1100, 90); assert.equal(r.pct, 85); assert.equal(r.grade, 'A'); assert.equal(r.needForTarget, 55); });
test('grade edges', () => { assert.equal(grade(90), 'A+'); assert.equal(grade(39.99), 'F'); });
test('obtained over total', () => { assert.throws(() => calc(11, 10, 0), /cannot be more/); });
