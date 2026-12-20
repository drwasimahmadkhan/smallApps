const test = require('node:test');
const assert = require('node:assert/strict');
const { diff } = require('./logic.js');
test('leap year span', () => { const r = diff('2024-01-01', '2025-01-01'); assert.equal(r.days, 366); assert.deepEqual(r.ymd, { years: 1, months: 0, days: 0 }); });
test('include end', () => { assert.equal(diff('2026-03-01', '2026-03-01', true).days, 1); });
test('weekdays', () => { const r = diff('2026-12-14', '2026-12-21'); assert.equal(r.weekdays, 5); assert.equal(r.weekend, 2); });
test('swap', () => { const r = diff('2026-02-10', '2026-02-01'); assert.equal(r.days, 9); assert.equal(r.swapped, true); });
test('month end borrow', () => { assert.deepEqual(diff('2026-01-31', '2026-03-01').ymd, { years: 0, months: 1, days: 1 }); });
test('compute: 2026-01-01 to 2026-12-25 is 358 days, 11 months 24 days', () => {
  const { spec } = require('./logic.js');
  const r = spec.compute({ a: '2026-01-01', b: '2026-12-25', inc: false });
  assert.equal(r.items[0].value, '11 months, 24 days');
  assert.equal(r.items[1].value, '358');
  assert.equal(r.items[2].value, '51 weeks 1 day');
  assert.equal(r.items[3].value, '256'); // 51 full weeks x 5 + Thu 2026-12-24
});
test('rejects impossible dates', () => {
  assert.throws(() => diff('2026-02-30', '2026-03-01'), /real calendar date/);
  assert.throws(() => diff('tomorrow', '2026-03-01'), /YYYY-MM-DD/);
});
test('"Include the end date" only counts when ticked: a saved "false" string does not add a day', () => {
  const { spec } = require('./logic.js');
  assert.equal(spec.compute({ a: '2026-03-01', b: '2026-03-08', inc: 'false' }).items[1].value, '7');
  assert.equal(spec.compute({ a: '2026-03-01', b: '2026-03-08', inc: true }).items[1].value, '8');
  assert.equal(spec.compute({ a: '2026-03-01', b: '2026-03-01', inc: false }).items[0].value, '0 days');
});
test('defaults are worked out fresh (start today, end three months on)', () => {
  const { spec } = require('./logic.js');
  assert.equal(typeof spec.inputs[0].value, 'function');
  assert.equal(typeof spec.inputs[1].value, 'function');
});
