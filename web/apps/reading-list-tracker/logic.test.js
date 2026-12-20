const test = require('node:test');
const assert = require('node:assert/strict');
const { spec } = require('./logic.js');
const books = [
  { title: 'Atomic Habits', author: 'James Clear', pages: '320', read: '320', by: '' },
  { title: 'Aangan', author: 'Khadija Mastoor', pages: '450', read: '200', by: '2026-12-31' },
  { title: 'Sapiens', author: 'Yuval Noah Harari', pages: '443', read: '0', by: '' }];
const base = { books, pace: '25', today: '2026-12-17' };

test('defaults by hand: 520 of 1,213 pages read, 693 left = 28 days at 25 a day', () => {
  const r = spec.compute(base);
  assert.deepEqual(r.items.map(i => i.value), ['1 of 3 books', '1 / 1', '520 of 1,213 (42.9%)', '693',
    'Wednesday, 13 January 2027 (28 days)']);
  assert.deepEqual(r.table.rows.map(x => x[1]), ['Finished', 'Reading', 'To read']);
});

test('finish dates one book at a time: Aangan 250 pages = 10 days, then Sapiens at 693 pages', () => {
  const rows = spec.compute(base).table.rows;
  assert.equal(rows[1][4], '2026-12-26');
  assert.equal(rows[2][4], '2027-01-13');
  assert.equal(rows[0][4], '—');
  // 17 Dec to 31 Dec inclusive is 15 days: 250 / 15 = 16.7, so 17 pages a day
  assert.equal(rows[1][5], '17 a day');
  assert.equal(rows[0][2], '320/320');
});

test('targets beyond the pace, passed dates and a list that is all read', () => {
  const slow = spec.compute(Object.assign({}, base, { pace: '10' })).table.rows[1];
  assert.equal(slow[4], '2027-01-10'); // 250 / 10 = 25 reading days: 17 Dec is day 1, 10 Jan is day 25
  assert.equal(slow[5], '17 a day (later than your pace allows)');
  const late = spec.compute(Object.assign({}, base, { today: '2027-01-02' })).table.rows[1];
  assert.equal(late[5], 'Date has passed');
  const done = spec.compute({ books: [{ title: 'A', pages: '100', read: '100' }], pace: '20', today: '2026-12-17' });
  assert.equal(done.items[4].value, 'Everything is read');
  assert.equal(done.bars[0].value, 100);
});

test('blank pages read counts as not started; a book is finished on the same day when its pages fit', () => {
  const r = spec.compute({ books: [{ title: 'Short', pages: '20', read: '' }], pace: '25', today: '2026-12-17' });
  assert.equal(r.table.rows[0][1], 'To read');
  assert.equal(r.table.rows[0][4], '2026-12-17');
  assert.equal(r.items[4].value, 'Thursday, 17 December 2026 (1 day)');
});

test('refuses impossible books and a bad pace with a clear message', () => {
  const one = b => Object.assign({}, base, { books: [Object.assign({ title: 'X', pages: '100', read: '10' }, b)] });
  assert.throws(() => spec.compute(one({ read: '150' })), /pages read \(150\) is more than the book's 100 pages/);
  assert.throws(() => spec.compute(one({ pages: '0' })), /at least 1/);
  assert.throws(() => spec.compute(one({ read: '12.5' })), /whole number/);
  assert.throws(() => spec.compute(one({ title: '' })), /title/);
  assert.throws(() => spec.compute(Object.assign({}, base, { pace: '0' })), /at least 1/);
  assert.throws(() => spec.compute(Object.assign({}, base, { pace: 'lots' })), /valid number/);
  assert.throws(() => spec.compute(Object.assign({}, base, { books: [] })), /at least one book/);
});
