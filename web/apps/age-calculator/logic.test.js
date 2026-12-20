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

test('re-audit: blank "age on" date means today; born today says so instead of "happy birthday"', () => {
  const { spec } = require('./logic.js');
  const today = L.todayISO();
  const r = spec.compute({ dob: today, on: '' });
  assert.equal(r.items[0].value, '0 years, 0 months, 0 days');
  assert.match(r.items[1].value, /^Born today; first birthday /);
  assert.equal(r.items[6].value, '1 on the first birthday');
});
test('re-audit: born 31 Jan 2000, on 1 Mar 2026 = 26 years 1 month 1 day; total days 9,526', () => {
  // whole months clamp: 31 Jan 2000 + 313 months = 28 Feb 2026, then 1 more day
  const r = age('2000-01-31', '2026-03-01');
  assert.deepEqual(r.ymd, { years: 26, months: 1, days: 1 });
  // 26 years from 31 Jan 2000 = 31 Jan 2026: 26 x 365 + 7 leap days (2000, 04, 08, 12, 16, 20, 24) = 9,497; + 29 days to 1 Mar = 9,526
  assert.equal(r.days, 9526);
  assert.equal(L.formatDate(r.nextBirthday), '2027-01-31');
});
