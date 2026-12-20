const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, parseDateTime, breakdown } = require('./logic.js');
const base = { event: 'New Year 2027', target: '2027-01-01T00:00', from: '2026-12-16T10:00', live: true };

test('16 Dec 10:00 to 1 Jan 00:00 is 15 days 14 hours (374 hours)', () => {
  const r = spec.compute(base);
  assert.equal(r.items[0].label, 'Time left to New Year 2027');
  assert.equal(r.items[0].value, '15 days 14 h 0 min 0 s');
  assert.equal(r.items[2].value, '15.58'); // 374 / 24
  assert.equal(r.items[3].value, '374');
  assert.equal(r.items[4].value, '22,440');
  assert.equal(r.items[5].value, '1,346,400');
  assert.equal(r.items[6].value, '2 weeks 1 day');
  assert.equal(r.items[1].value, 'Friday, 1 January 2027, 00:00');
});

test('leap day and seconds are counted', () => {
  const b = breakdown(parseDateTime('2028-02-28T00:00'), parseDateTime('2028-03-01 00:00'));
  assert.equal(b.days, 2); // 2028 is a leap year: 28 Feb, 29 Feb
  const c = breakdown(parseDateTime('2027-01-01T00:00'), parseDateTime('2027-01-01T00:01:30'));
  assert.deepEqual([c.days, c.h, c.m, c.s], [0, 0, 1, 30]);
  assert.equal(parseDateTime('2027-01-01') , parseDateTime('2027-01-01T00:00'));
});

test('a past moment counts up and says so', () => {
  const r = spec.compute({ ...base, event: 'Exam', target: '2026-12-15T09:30' });
  assert.equal(r.items[0].label, 'Exam passed');
  assert.equal(r.items[0].value, '1 day 0 h 30 min 0 s ago');
  assert.equal(spec.compute({ ...base, target: base.from }).items[0].value, 'It is now!');
});

test('blank start uses the device clock and never throws in Node', () => {
  const r = spec.compute({ ...base, from: '', target: '2200-01-01T00:00' });
  assert.match(r.items[0].value, /^\d[\d,]* days \d+ h \d+ min \d+ s$/);
  assert.match(r.items[7].value, /^now, /);
});

test('refuses empty, impossible and out-of-range times', () => {
  assert.throws(() => spec.compute({ ...base, target: '' }), /Choose the date and time/);
  assert.throws(() => spec.compute({ ...base, target: '2027-13-01T00:00' }), /not a real calendar date/);
  assert.throws(() => spec.compute({ ...base, target: '2027-01-01T24:00' }), /does not exist/);
  assert.throws(() => spec.compute({ ...base, target: 'tomorrow' }), /like 2027-01-01 09:30/);
  assert.throws(() => spec.compute({ ...base, from: '1800-01-01T00:00' }), /between the years 1900 and 2200/);
});
