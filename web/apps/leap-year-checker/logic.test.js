const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, between, nextLeap } = require('./logic.js');
const run = v => spec.compute(Object.assign({ year: '2024', from: '2000', to: '2050' }, v));

test('the century rule: 1900 and 2100 are not leap years, 2000 and 2400 are', () => {
  assert.equal(run({ year: '1900' }).items[0].value, 'Not a leap year');
  assert.match(run({ year: '1900' }).items[1].value, /divides by 100 but not by 400/);
  assert.equal(run({ year: '2000' }).items[0].value, 'Leap year');
  assert.equal(run({ year: '2100' }).items[0].value, 'Not a leap year');
  assert.equal(run({ year: '2400' }).items[2].value, '366 / 29');
});

test('2024 is leap; the leap years around 2100 skip 2100 (2096 then 2104)', () => {
  const r = run({});
  assert.equal(r.items[0].value, 'Leap year');
  assert.equal(r.items[3].value, '2020');
  assert.equal(r.items[4].value, '2028');
  assert.equal(nextLeap(2096, 1), 2104);
  assert.equal(nextLeap(2104, -1), 2096);
});

test('counts: 2000 to 2050 has 13 leap years; 1901 to 2000 has 25; 2001 to 2100 has 24', () => {
  const r = run({});
  assert.equal(r.items[5].value, '13 of 51 years');
  assert.equal(r.text.split(', ')[0], '2000');
  assert.equal(between(1901, 2000).length, 25);
  assert.equal(between(2001, 2100).length, 24);
  // 29 February 2024 was a Thursday, 2000 a Tuesday
  assert.deepEqual(r.table.rows[6], ['7', '2024', 'Thursday']);
  assert.deepEqual(r.table.rows[0], ['1', '2000', 'Tuesday']);
});

test('small years and ranges with no leap year', () => {
  const r = run({ year: '3', from: '2001', to: '2003' });
  assert.equal(r.items[3].value, 'none before year 4');
  assert.equal(r.items[4].value, '4');
  assert.equal(r.text, 'No leap years in this range.');
  assert.match(r.items[6].value, /Julian/);
});

test('refuses bad years with a friendly message', () => {
  assert.throws(() => run({ year: '2024.5' }), /whole number/);
  assert.throws(() => run({ year: '0' }), /at least 1/);
  assert.throws(() => run({ year: 'abc' }), /valid number/);
  assert.throws(() => run({ to: '1999' }), /end on or after/);
  assert.throws(() => run({ to: '10000' }), /at most 9999/);
});
