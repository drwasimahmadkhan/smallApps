const test = require('node:test');
const assert = require('node:assert/strict');
const { maxHR, zones, spec } = require('./logic.js');
test('tanaka', () => { assert.equal(maxHR(40), 180); });
test('zones', () => { assert.deepEqual(zones(200, null)[1].slice(1), [120, 140]); assert.deepEqual(zones(200, 60)[1].slice(1), [144, 158]); });
test('validation', () => { assert.throws(() => spec.compute({ age: '30', rest: '200', max: '' })); assert.equal(spec.compute({ age: '30', rest: '', max: '195' }).items[0].value, '195 bpm'); });
