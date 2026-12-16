const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../../shared/lib.js');
const { lmpFrom, plan, spec } = require('./logic.js');
test('naegele rule', () => { const p = plan(L.parseDate('2026-01-01'), L.parseDate('2026-03-12')); assert.equal(L.formatDate(p.due), '2026-10-08'); assert.equal(p.weeks, 10); assert.equal(p.rem, 0); });
test('cycle and conception', () => { assert.equal(L.formatDate(lmpFrom({ method: 'lmp', date: '2026-01-01', cycle: '32' })), '2026-01-05'); assert.equal(L.formatDate(lmpFrom({ method: 'conception', date: '2026-01-15' })), '2026-01-01'); assert.equal(L.formatDate(lmpFrom({ method: 'ivf', date: '2026-01-20', embryo: '5' })), '2026-01-01'); });
test('future date rejected', () => { assert.throws(() => spec.compute({ method: 'lmp', date: '2026-05-01', cycle: '28', today: '2026-04-01' }), /future/); });
