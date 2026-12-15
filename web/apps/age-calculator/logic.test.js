const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../../shared/lib.js');
const { age } = require('./logic.js');
test('exact age', () => { const r = age('1990-06-15', '2026-12-15'); assert.deepEqual(r.ymd, { years: 36, months: 6, days: 0 }); assert.equal(L.formatDate(r.nextBirthday), '2027-06-15'); });
test('birthday today', () => { assert.equal(age('2000-12-15', '2026-12-15').untilNext, 0); });
test('leap day birthday', () => { assert.equal(L.formatDate(age('2004-02-29', '2026-03-10').nextBirthday), '2027-02-28'); });
test('future dob rejected', () => { assert.throws(() => age('2030-01-01', '2026-01-01'), /before/); });
