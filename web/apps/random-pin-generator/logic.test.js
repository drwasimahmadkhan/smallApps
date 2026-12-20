const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../../shared/lib.js');
const { spec, patterns, allowedCount, generate, RULES } = require('./logic.js');
const only = k => { const on = {}; Object.keys(RULES).forEach(r => { on[r] = r === k; }); return on; };
const all = { same: true, run: true, repeat: true, pairs: true, date: true, common: true };
const base = { length: '4', count: '5', check: '' };

test('each rule alone removes the hand-counted number of 4-digit PINs', () => {
  assert.equal(10000 - allowedCount(4, only('same')).allowed, 10);     // 0000 to 9999
  assert.equal(10000 - allowedCount(4, only('run')).allowed, 20);      // 10 up (0123 ... 9012) + 10 down
  assert.equal(10000 - allowedCount(4, only('repeat')).allowed, 100);  // aaaa and abab
  assert.equal(10000 - allowedCount(4, only('pairs')).allowed, 100);   // aabb
  // 200 years 1900-2099 + 366 DDMM + 366 MMDD - 144 read both ways - 24 years that are also DDMM = 764
  assert.equal(10000 - allowedCount(4, only('date')).allowed, 764);
  assert.equal(10000 - allowedCount(4, only('common')).allowed, 22);
});

test('all rules together leave 9,042 of 10,000 four-digit PINs (union worked out by hand: 958 removed)', () => {
  const r = spec.compute(base, 99);
  assert.equal(r.items[1].value, '9,042 of 10,000 (9.58% skipped)');
  assert.equal(r.items[2].value, '13.1 bits (a lucky first guess: 1 in 9,042)');
  const pins = r.text.split('\n');
  assert.equal(pins.length, 5);
  assert.equal(new Set(pins).size, 5);
  for (const p of pins) { assert.match(p, /^\d{4}$/); assert.deepEqual(patterns(p), []); }
});

test('pattern check names what is wrong with a PIN', () => {
  assert.deepEqual(patterns('1234'), ['run', 'common']);
  assert.deepEqual(patterns('7890'), ['run']);
  assert.deepEqual(patterns('123123'), ['repeat', 'date', 'common']); // also 12/31/23 month first
  assert.deepEqual(patterns('445566'), ['pairs']);
  assert.deepEqual(patterns('140899'), ['date']);       // 14 Aug 1999
  assert.deepEqual(patterns('19871231'), ['date']);     // 31 Dec 1987 written year first
  assert.deepEqual(patterns('2580'), ['common']);
  assert.deepEqual(patterns('7316'), []);
  const r = spec.compute(Object.assign({}, base, { check: '1 9 8 7' }), 1);
  assert.equal(r.items[3].value, 'Easy to guess: looks like a year or a date');
});

test('longer PINs and unticked rules', () => {
  const g = generate(8, 20, all, L.rng(5));
  assert.ok(g.every(p => /^\d{8}$/.test(p) && patterns(p).length === 0));
  const r = spec.compute(Object.assign({}, base, { length: '10', count: '2' }), 2);
  assert.match(r.items[1].value, /^about /);
  const none = spec.compute(Object.assign({ no_same: false, no_run: false, no_repeat: false, no_pairs: false, no_date: false, no_common: false }, base), 3);
  assert.equal(none.items[1].value, '10,000 of 10,000 (0.00% skipped)');
});

test('refuses bad lengths, counts and checks with a clear message', () => {
  assert.throws(() => spec.compute(Object.assign({}, base, { length: '3' })), /at least 4/);
  assert.throws(() => spec.compute(Object.assign({}, base, { length: '13' })), /at most 12/);
  assert.throws(() => spec.compute(Object.assign({}, base, { count: '1.5' })), /whole number/);
  assert.throws(() => spec.compute(Object.assign({}, base, { check: '12ab' })), /4 to 12 digits/);
  assert.throws(() => spec.compute(Object.assign({}, base, { length: 'four' })), /valid number/);
});
