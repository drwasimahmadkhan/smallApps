const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const L = require('../../shared/lib.js');

test('valid v4 format and unique', () => {
  const list = app.make(500, false, false, L.rng(42));
  for (const u of list) assert.match(u, /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/);
  assert.equal(new Set(list).size, 500);
});
test('upper case without hyphens', () => { const [u] = app.make(1, true, true, L.rng(1)); assert.match(u, /^[0-9A-F]{32}$/); });
test('v7 puts the millisecond time first (1700000000000 ms = 0x018bcfe56800)', () => {
  const u = app.uuid7(L.rng(3), 1700000000000);
  assert.equal(u.slice(0, 13), '018bcfe5-6800');
  assert.match(u, /^[0-9a-f]{8}-[0-9a-f]{4}-7[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/);
});
test('v7 ids sort in creation order', () => {
  const list = app.make(50, false, false, L.rng(9), '7', 1700000000000);
  assert.deepEqual([...list].sort(), list);
  assert.equal(new Set(list).size, 50);
});
test('compute generates the requested count', () => {
  const r = app.spec.compute({ count: '3', version: '7', upper: false, nohyphen: false });
  assert.equal(r.text.split('\n').length, 3); assert.equal(r.items[1].value, 'v7');
});
test('rejects bad counts and versions', () => {
  assert.throws(() => app.spec.compute({ count: '0', version: '4' }), /at least 1/);
  assert.throws(() => app.spec.compute({ count: '1001', version: '4' }), /at most 1000/);
  assert.throws(() => app.spec.compute({ count: '2.5', version: '4' }), /whole number/);
  assert.throws(() => app.spec.compute({ count: '1', version: '1' }), /version 4 or 7/);
});
