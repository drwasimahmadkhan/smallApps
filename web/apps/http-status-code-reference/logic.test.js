const test = require('node:test');
const assert = require('node:assert/strict');
const { search, lookup, spec, CODES } = require('./logic.js');
const form = { q: '', cls: 'all', unofficial: false };

test('registry is complete: 63 official codes, no duplicates, names per RFC 9110', () => {
  const official = CODES.filter(c => !c[3].startsWith('Unofficial'));
  // IANA registry: 1xx 4, 2xx 10, 3xx 9, 4xx 29, 5xx 11 = 63
  assert.equal(official.length, 63);
  assert.equal(new Set(CODES.map(c => c[0])).size, CODES.length);
  assert.equal(lookup(404).name, 'Not Found');
  assert.equal(lookup(422).name, 'Unprocessable Content');
  assert.equal(lookup(413).name, 'Content Too Large');
  assert.equal(lookup(308).name, 'Permanent Redirect');
});
test('search by number prefix, class and words', () => {
  assert.deepEqual(search('50', 'all', false).map(c => c[0]), [500, 501, 502, 503, 504, 505, 506, 507, 508]);
  assert.equal(search('2xx', 'all', false).length, 10);
  assert.deepEqual(search('timeout', 'all', false).map(c => c[0]), [408, 504]);
  assert.deepEqual(search('timeout', 'all', true).map(c => c[0]), [408, 504, 522, 524]);
  assert.deepEqual(search('redirect', '3', false).map(c => c[0]), [302, 307, 308]);
});
test('unknown but valid code explains its class', () => {
  const d = lookup(299);
  assert.equal(d.known, false);
  assert.match(d.cls, /^2xx Success/);
  const r = spec.compute({ ...form, q: '429' });
  assert.equal(r.items[0].label, '429 Too Many Requests');
  assert.equal(r.items[2].value, 'RFC 6585');
});
test('nginx 499 only with unofficial codes on', () => {
  assert.equal(spec.compute({ ...form, q: '499' }).table.rows.length, 0);
  const r = spec.compute({ ...form, q: '499', unofficial: true });
  assert.equal(r.table.rows[0][1], 'Client Closed Request');
});
test('refuses codes outside 100-599', () => {
  assert.throws(() => spec.compute({ ...form, q: '600' }), /100 to 599/);
  assert.throws(() => spec.compute({ ...form, q: '099' }), /100 to 599/);
  assert.throws(() => spec.compute({ ...form, q: '12345' }), /100 to 599/);
  assert.throws(() => lookup(404.5), /whole numbers/);
});
