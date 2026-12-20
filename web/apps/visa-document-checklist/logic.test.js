const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const base = () => ({ purpose: 'tourist', job: 'employed', travel: '2027-06-10', back: '2027-06-24', expiry: '2027-11-30', sponsor: false, oneParent: false, visited: true, have: '1, 4, 5' });

test('defaults by hand: 6 basic + 5 short-stay + 1 tourist + 3 salaried + 1 earlier visas = 16 items, 3 ready', () => {
  const r = app.spec.compute(base());
  assert.equal(r.table.rows.length, 16);
  assert.equal(r.items[0].value, '3 of 16 documents');
  assert.equal(r.items[3].value, '2, 3, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16');
  // 24 June + 6 months = 24 December; expiry 30 November is 24 days short
  assert.equal(r.items[1].value, 'Renew first: it must be valid to at least 2027-12-24, 24 days after it expires.');
  assert.equal(r.items[2].value, '15 days (2027-06-10 to 2027-06-24)');
});

test('passport valid long enough, expired, and month-end 6 months later', () => {
  assert.match(app.spec.compute(Object.assign(base(), { expiry: '2027-12-24' })).items[1].value, /^OK: valid to 2027-12-24/);
  assert.match(app.spec.compute(Object.assign(base(), { expiry: '2027-06-01' })).items[1].value, /^EXPIRED/);
  // 31 August + 6 months is 29 February 2028 (leap year, clamped month end)
  assert.match(app.spec.compute(Object.assign(base(), { travel: '2027-08-20', back: '2027-08-31', expiry: '2028-02-28' })).items[1].value, /at least 2028-02-29, 1 day after/);
});

test('list follows purpose and situation', () => {
  const umrah = app.checklist('umrah', 'retired', {});
  assert.equal(umrah.length, 13); // 6 + 3 short-stay (no flight reservation or cover letter) + 3 Umrah + 1 pension
  assert.ok(umrah.some(d => /Meningitis/.test(d[0])));
  const work = app.checklist('work', 'employed', {});
  assert.equal(work.length, 14); // 6 + 5 work + 3 salaried, no hotel or insurance items
  assert.ok(work.some(d => /Protector/.test(d[0])) && !work.some(d => /Accommodation/.test(d[0])));
  const kid = app.checklist('family', 'child', { sponsor: true, oneParent: true });
  assert.equal(kid.length, 6 + 5 + 3 + 3 + 3 + 1);
  const r = app.spec.compute(Object.assign(base(), { travel: '2027-01-01', back: '2027-04-15', have: '1-16' }));
  assert.equal(r.items[3].value, 'nothing, you have every item on this list');
  assert.equal(r.items[4].value, 'Your stay is 105 days; short-stay visas (like Schengen) usually allow at most 90 days.');
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => app.spec.compute(Object.assign(base(), { back: '2027-06-01' })), /before the travel date/);
  assert.throws(() => app.spec.compute(Object.assign(base(), { have: '1, 17' })), /only 16 items/);
  assert.throws(() => app.spec.compute(Object.assign(base(), { have: 'passport' })), /not an item number/);
  assert.throws(() => app.spec.compute(Object.assign(base(), { have: '7-5' })), /smaller number first/);
  assert.throws(() => app.spec.compute(Object.assign(base(), { have: '0' })), /at least 1/);
  assert.throws(() => app.spec.compute(Object.assign(base(), { purpose: 'constructor' })), /Choose a valid purpose/);
  assert.throws(() => app.spec.compute(Object.assign(base(), { oneParent: true })), /applies only when/);
  assert.throws(() => app.spec.compute(Object.assign(base(), { expiry: '' })), /passport expiry date/);
});
