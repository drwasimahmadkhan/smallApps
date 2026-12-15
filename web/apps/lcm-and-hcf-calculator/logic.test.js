const test = require('node:test');
const assert = require('node:assert/strict');
const { calc, parse, factor } = require('./logic.js');
test('basic', () => { const r = calc(parse('12 18 30')); assert.equal(r.hcf, 6n); assert.equal(r.lcm, 180n); });
test('big numbers exact', () => { assert.equal(calc(parse('123456789012345678, 2')).lcm, 123456789012345678n); });
test('factors', () => { assert.equal(factor(360n), '2^3 × 3^2 × 5'); assert.equal(factor(97n), '97'); });
test('invalid', () => { assert.throws(() => parse('5'), /at least two/); assert.throws(() => parse('5, -2'), /not a positive/); assert.throws(() => parse('0 5'), /not a positive/); });
