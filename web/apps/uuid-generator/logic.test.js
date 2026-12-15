const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const L = require('../../shared/lib.js');
test('valid v4 format and unique', () => {
  const list = app.make(500, false, false, L.rng(42));
  for (const u of list) assert.match(u, /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/);
  assert.equal(new Set(list).size, 500);
});
test('options', () => { const [u] = app.make(1, true, true, L.rng(1)); assert.match(u, /^[0-9A-F]{32}$/); });
