const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, toHijri, toGregorian, isLeap, hijriToJdn } = require('./logic.js');
const L = require('../../shared/lib.js');
const run = o => spec.compute(Object.assign({ dir: 'g2h', gdate: '2024-07-08', hd: '1', hm: '9', hy: '1447', adjust: '0' }, o));

test('epoch: 1 Muharram 1 AH is JDN 1948440 = Friday 19 July 622 (Gregorian, = 16 July Julian)', () => {
  assert.equal(hijriToJdn(1, 1, 1), 1948440);
  const g = toGregorian(1, 1, 1, 0);
  assert.equal(L.formatDate(g), '0622-07-19');
  assert.equal(g.getUTCDay(), 5);
});
test('2000-01-01 (JDN 2451545): 1420 AH starts at JDN 2451286, 259 days on = 24 Ramadan 1420', () => {
  assert.deepEqual(toHijri('2000-01-01', 0), { y: 1420, m: 9, d: 24 });
});
test('1 Muharram 1446 = 1948439 + 1445 x 354 + 530 + 1 = JDN 2460500 = Monday 8 July 2024', () => {
  const r = run({});
  assert.equal(r.items[0].value, '1 Muharram 1446 AH');
  assert.equal(r.items[1].value, 'Monday');
  assert.equal(r.items[4].value, '354 days');
});
test('Hijri to Gregorian: 1 Ramadan 1447 = Wednesday 18 February 2026; month table', () => {
  const r = run({ dir: 'h2g', hd: '1', hm: '9', hy: '1447' });
  assert.equal(r.items[0].value, 'Wednesday, 18 February 2026');
  assert.equal(r.items[1].value, '2026-02-18');
  assert.deepEqual(r.table.rows[8], ['Ramadan', 'Wednesday, 18 February 2026', 30]);
  assert.equal(r.table.rows.length, 12);
});
test('leap years and moon-sighting adjustment: 1445 is leap, so 30 Dhu al-Hijjah exists', () => {
  assert.equal(isLeap(1445), true);   // (14 + 11 x 1445) mod 30 = 9 < 11
  assert.equal(isLeap(1446), false);  // ... = 20
  assert.deepEqual(toHijri('2024-07-08', -1), { y: 1445, m: 12, d: 30 });
  const g = toGregorian(1446, 1, 1, -1);
  assert.equal(L.formatDate(g), '2024-07-09');
  for (const iso of ['1999-12-31', '2026-12-16', '2100-03-01']) {
    const h = toHijri(iso, 0);
    assert.equal(L.formatDate(toGregorian(h.y, h.m, h.d, 0)), iso); // round trip
  }
});
test('refuses dates before the Hijri era, day 30 of a 29-day month, bad days and text', () => {
  assert.throws(() => run({ gdate: '0622-07-18' }), /starts on 19 July 622/);
  assert.throws(() => run({ gdate: '0500-01-01' }), /between the years 622 and 2300/);
  assert.throws(() => run({ dir: 'h2g', hd: '30', hm: '2', hy: '1447' }), /Safar 1447 has 29 days/);
  assert.throws(() => run({ dir: 'h2g', hd: '31' }), /at most 30/);
  assert.throws(() => run({ dir: 'h2g', hy: 'abc' }), /valid number/);
  assert.throws(() => run({ gdate: '2024-02-30' }), /real calendar date/);
  assert.throws(() => run({ adjust: '5' }), /Choose a valid adjustment/);
});
