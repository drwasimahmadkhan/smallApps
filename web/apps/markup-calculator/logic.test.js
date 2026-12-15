const test = require('node:test');
const assert = require('node:assert/strict');
const { fromCost, analyse } = require('./logic.js');
test('markup vs margin', () => { assert.equal(fromCost(800, 25, 'markup'), 1000); assert.equal(fromCost(800, 20, 'margin'), 1000); });
test('analyse', () => { const r = analyse(800, 1000); assert.equal(r.markup, 25); assert.equal(r.margin, 20); });
test('margin 100 rejected', () => { assert.throws(() => fromCost(1, 100, 'margin'), /below 100/); });
