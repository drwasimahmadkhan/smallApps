const test = require('node:test');
const assert = require('node:assert/strict');
const { diff } = require('./logic.js');
test('leap year span', () => { const r = diff('2024-01-01', '2025-01-01'); assert.equal(r.days, 366); assert.deepEqual(r.ymd, { years: 1, months: 0, days: 0 }); });
test('include end', () => { assert.equal(diff('2026-03-01', '2026-03-01', true).days, 1); });
test('weekdays', () => { const r = diff('2026-12-14', '2026-12-21'); assert.equal(r.weekdays, 5); assert.equal(r.weekend, 2); });
test('swap', () => { const r = diff('2026-02-10', '2026-02-01'); assert.equal(r.days, 9); assert.equal(r.swapped, true); });
test('month end borrow', () => { assert.deepEqual(diff('2026-01-31', '2026-03-01').ymd, { years: 0, months: 1, days: 1 }); });
