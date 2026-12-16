const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../../shared/lib.js');
const { age } = require('./logic.js');
test('exact age', () => { const r = age('1990-06-15', '2026-12-15'); assert.deepEqual(r.ymd, { years: 36, months: 6, days: 0 }); assert.equal(L.formatDate(r.nextBirthday), '2027-06-15'); });
test('birthday today', () => { assert.equal(age('2000-12-15', '2026-12-15').untilNext, 0); });
test('leap day birthday', () => { assert.equal(L.formatDate(age('2004-02-29', '2026-03-10').nextBirthday), '2027-02-28'); });
test('future dob rejected', () => { assert.throws(() => age('2030-01-01', '2026-01-01'), /before/); });
test('compute with a fixed date: born Friday 1990-06-15, 36 years 6 months on 2026-12-15', () => {
  const { spec } = require('./logic.js');
  const r = spec.compute({ dob: '1990-06-15', on: '2026-12-15' });
  assert.equal(r.items[0].value, '36 years, 6 months, 0 days');
  assert.equal(r.items[1].value, 'Tuesday, 15 June 2027 (in 182 days)');
  assert.equal(r.items[4].value, '13,332'); // 36 x 365 + 9 leap days + 183 (Jun 15 -> Dec 15)
  assert.equal(r.items[5].value, 'Friday');
  assert.equal(r.items[6].value, '37 on the next birthday');
});
test('rejects impossible dates and ages over 150', () => {
  assert.throws(() => age('1990-02-30', '2026-01-01'), /real calendar date/);
  assert.throws(() => age('1800-01-01', '2026-01-01'), /150 years/);
});
