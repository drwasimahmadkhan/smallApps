const test = require('node:test');
const assert = require('node:assert/strict');
const { tip, spec } = require('./logic.js');
test('basic split', () => { const r = tip(1000, 10, 4, 0); assert.equal(r.total, 1100); assert.equal(r.each, 275); });
test('rounding up', () => { const r = tip(1000, 10, 3, 10); assert.equal(r.each, 370); assert.ok(Math.abs(r.extra - 10) < 1e-9); });
test('exact amount not rounded further', () => { assert.equal(tip(300, 0, 3, 100).each, 100); });
test('rejects zero people', () => { assert.throws(() => spec.compute({ bill: '1', pct: '1', people: '0', round: '0' }), /People/); });
