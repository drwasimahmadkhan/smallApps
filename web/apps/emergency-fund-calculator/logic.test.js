const test = require('node:test');
const assert = require('node:assert/strict');
const { plan, spec } = require('./logic.js');
test('plan', () => { const r = plan(100, 150, 6, 9); assert.equal(r.target, 600); assert.equal(r.gap, 450); assert.equal(r.covered, 1.5); assert.equal(r.perMonth, 50); });
test('reached', () => { const r = spec.compute({ essential: '100', saved: '1000', job: 'stable', months: '6' }); assert.equal(r.items[2].value, 'Target reached'); });
