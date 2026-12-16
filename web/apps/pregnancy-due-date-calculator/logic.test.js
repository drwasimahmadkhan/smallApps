const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../../shared/lib.js');
const { lmpFrom, plan, spec } = require('./logic.js');
test('naegele rule', () => { const p = plan(L.parseDate('2026-01-01'), L.parseDate('2026-03-12')); assert.equal(L.formatDate(p.due), '2026-10-08'); assert.equal(p.weeks, 10); assert.equal(p.rem, 0); });
test('cycle and conception', () => { assert.equal(L.formatDate(lmpFrom({ method: 'lmp', date: '2026-01-01', cycle: '32' })), '2026-01-05'); assert.equal(L.formatDate(lmpFrom({ method: 'conception', date: '2026-01-15' })), '2026-01-01'); assert.equal(L.formatDate(lmpFrom({ method: 'ivf', date: '2026-01-20', embryo: '5' })), '2026-01-01'); });
test('future date rejected', () => { assert.throws(() => spec.compute({ method: 'lmp', date: '2026-05-01', cycle: '28', today: '2026-04-01' }), /future/); });
test('compute with fixed today: LMP 2026-01-01 on 2026-03-12 is 10 weeks, due Thursday 8 October 2026', () => {
  const r = spec.compute({ method: 'lmp', date: '2026-01-01', cycle: '28', embryo: '5', today: '2026-03-12' });
  assert.equal(r.items[0].value, 'Thursday, 8 October 2026');
  assert.equal(r.items[1].value, '10 weeks 0 days (First trimester)');
  assert.equal(r.items[2].value, '210');
  assert.equal(r.items[3].value, '2026-09-17 to 2026-10-22');
});
test('day-3 IVF transfer: LMP = transfer - 17 days', () => {
  assert.equal(L.formatDate(lmpFrom({ method: 'ivf', date: '2026-01-20', embryo: '3' })), '2026-01-03');
  assert.throws(() => lmpFrom({ method: 'ivf', date: '2026-01-20', embryo: '4' }), /day 3 or day 5/);
  assert.throws(() => spec.compute({ method: 'lmp', date: '2025-01-01', cycle: '28', today: '2026-04-01' }), /44 weeks/);
  assert.throws(() => spec.compute({ method: 'lmp', date: '2026-01-01', cycle: '60', today: '2026-04-01' }), /at most 45/);
});
