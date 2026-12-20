const test = require('node:test');
const assert = require('node:assert/strict');
const { query, parsePath, normalized, BOOKSTORE, spec } = require('./logic.js');
// The bookstore document used for the examples in RFC 9535 (Table 2/3); expected answers are the RFC's.
const q = p => query(BOOKSTORE, p).map(r => r.value);
const titles = p => q(p).map(b => b.title);

test('RFC 9535 bookstore examples', () => {
  assert.deepEqual(q('$.store.book[*].author'), ['Nigel Rees', 'Evelyn Waugh', 'Herman Melville', 'J. R. R. Tolkien']);
  assert.deepEqual(q('$..author'), ['Nigel Rees', 'Evelyn Waugh', 'Herman Melville', 'J. R. R. Tolkien']);
  assert.deepEqual(q('$.store..price'), [8.95, 12.99, 8.99, 22.99, 399]);
  assert.deepEqual(titles('$..book[2]'), ['Moby Dick']);
  assert.deepEqual(titles('$..book[-1]'), ['The Lord of the Rings']);
  assert.deepEqual(titles('$..book[0,1]'), ['Sayings of the Century', 'Sword of Honour']);
  assert.deepEqual(titles('$..book[:2]'), ['Sayings of the Century', 'Sword of Honour']);
  assert.deepEqual(titles('$..book[?@.isbn]'), ['Moby Dick', 'The Lord of the Rings']);
  assert.deepEqual(titles('$..book[?@.price<10]'), ['Sayings of the Century', 'Moby Dick']);
  // store 1 + book and bicycle 2 + four books 4 + their fields 4+4+5+5 + bicycle fields 2 = 27
  assert.equal(q('$..*').length, 27);
});

test('filters: && || ! brackets, strings and the legacy ?( ) form', () => {
  assert.deepEqual(titles("$.store.book[?@.category == 'fiction' && @.price > 10]"), ['Sword of Honour', 'The Lord of the Rings']);
  assert.deepEqual(titles('$.store.book[?(@.price < 9 || @.price > 20)]'), ['Sayings of the Century', 'Moby Dick', 'The Lord of the Rings']);
  assert.deepEqual(titles('$.store.book[?!@.isbn]'), ['Sayings of the Century', 'Sword of Honour']);
  assert.deepEqual(titles('$.store.book[?@.price <= 8.99]'), ['Sayings of the Century', 'Moby Dick']);
  // comparing a number with a string is never less-than (RFC 9535 2.3.5.2.2)
  assert.deepEqual(titles("$.store.book[?@.price < 'z']"), []);
  // $ inside a filter refers to the whole document: books cheaper than the bicycle
  assert.equal(q('$.store.book[?@.price < $.store.bicycle.price]').length, 4);
});

test('slices, quoted names and normalized paths', () => {
  const doc = '{"a b": [0, 1, 2, 3, 4, 5], "it\'s": {"x": null}}';
  assert.deepEqual(query(doc, "$['a b'][1:5:2]").map(r => r.value), [1, 3]);
  assert.deepEqual(query(doc, "$['a b'][::-2]").map(r => r.value), [5, 3, 1]);
  assert.deepEqual(query(doc, "$['a b'][-2:]").map(r => r.value), [4, 5]);
  assert.deepEqual(query(doc, "$['a b'][10]"), []);
  assert.deepEqual(query(doc, '$["it\'s"].x'), [{ path: "$['it\\'s']['x']", value: null }]);
  assert.equal(normalized(['store', 'book', 0, 'title']), "$['store']['book'][0]['title']");
});

test('defaults: cheap book titles', () => {
  const d = {}; spec.inputs.forEach(i => { d[i.id] = i.value; });
  const r = spec.compute(d);
  assert.equal(r.text, '[\n  "Sayings of the Century",\n  "Moby Dick"\n]');
  assert.equal(r.items[0].value, '2');
  assert.equal(r.items[3].value, "$['store']['book'][0]['title']");
  assert.equal(spec.compute({ ...d, show: 'paths' }).text, "$['store']['book'][0]['title']\n$['store']['book'][2]['title']");
});

test('refuses bad JSON and bad paths with friendly messages', () => {
  assert.throws(() => query('{bad}', '$'), /not valid JSON/);
  assert.throws(() => query('{}', 'store.book'), /must start with \$/);
  assert.throws(() => parsePath('$.store.book[0'), /character 15: expected \] or , but found "end of path"/);
  assert.throws(() => parsePath("$['open"), /not closed/);
  assert.throws(() => parsePath('$.store.book[?@.price <]'), /expected @, \$, a number/);
  assert.throws(() => parsePath('$.a b'), /unexpected "b"/);
  assert.throws(() => parsePath('$[?5]'), /not a test/);
});
