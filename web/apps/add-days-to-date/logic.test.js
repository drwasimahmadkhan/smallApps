const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../../shared/lib.js');
const { shift } = require('./logic.js');
const f = d => L.formatDate(d);
test('days and negative', () => { assert.equal(f(shift('2026-12-15', 20, 'days')), '2027-01-04'); assert.equal(f(shift('2026-03-01', -1, 'days')), '2026-02-28'); });
test('months clamp', () => { assert.equal(f(shift('2026-01-31', 1, 'months')), '2026-02-28'); assert.equal(f(shift('2024-02-29', 1, 'years')), '2025-02-28'); });
test('business days skip weekend', () => { assert.equal(f(shift('2026-12-18', 1, 'business')), '2026-12-21'); assert.equal(f(shift('2026-12-21', -1, 'business')), '2026-12-18'); });
test('friday weekend', () => { assert.equal(f(shift('2026-12-17', 1, 'business', [5])), '2026-12-19'); });
test('compute reports the result, weekday and day count', () => {
  const { spec } = require('./logic.js');
  const r = spec.compute({ date: '2026-12-15', n: '90', unit: 'days', weekend: '0,6' });
  assert.equal(r.items[1].value, '2027-03-15');
  assert.equal(r.items[0].value, 'Monday, 15 March 2027');
  assert.equal(spec.compute({ date: '2026-12-15', n: '10', unit: 'business', weekend: '0,6' }).items[1].value, '2026-12-29');
});
test('rejects bad amounts, bad dates and results past year 9999', () => {
  const { spec } = require('./logic.js');
  assert.throws(() => spec.compute({ date: '2026-12-15', n: '1.5', unit: 'days' }), /whole number/);
  assert.throws(() => spec.compute({ date: '2026-13-01', n: '1', unit: 'days' }), /real calendar date/);
  assert.throws(() => spec.compute({ date: '9999-12-01', n: '100', unit: 'years' }), /9999/);
  assert.throws(() => shift('2026-01-01', 1, 'fortnights'), /Choose what to add/);
});

test('re-audit: blank start date means today, and a 7-day weekend is refused instead of looping forever', () => {
  const { spec } = require('./logic.js');
  const today = L.todayISO();
  assert.equal(spec.compute({ date: '', n: '0', unit: 'days', weekend: '0,6' }).items[1].value, today);
  assert.throws(() => spec.compute({ date: '2026-12-15', n: '1', unit: 'business', weekend: '0,1,2,3,4,5,6' }), /weekend days/);
  assert.throws(() => spec.compute({ date: '2026-12-15', n: '1', unit: 'business', weekend: 'toString' }), /weekend days/);
  assert.throws(() => shift('2026-12-15', 1, 'business', [0, 1, 2, 3, 4, 5, 6]), /working day/);
});
test('re-audit: Friday-Saturday weekend: Thursday 17 Dec 2026 + 2 business days = Monday 21 Dec (Sun 20 is day 1); 31 Jan + 1 month = 28 Feb 2027', () => {
  const { spec } = require('./logic.js');
  assert.equal(spec.compute({ date: '2026-12-17', n: '2', unit: 'business', weekend: '5,6' }).items[0].value, 'Monday, 21 December 2026');
  assert.equal(spec.compute({ date: '2027-01-31', n: '1', unit: 'months', weekend: '0,6' }).items[1].value, '2027-02-28');
  assert.equal(spec.compute({ date: '2026-12-15', n: '-2', unit: 'weeks', weekend: '0,6' }).items[2].value, '-14');
});
