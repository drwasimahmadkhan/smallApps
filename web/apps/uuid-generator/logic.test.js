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
test('v7 ids sort in creation order and all carry the real time', () => {
  const list = app.make(1000, false, false, L.rng(9), '7', 1700000000000);
  assert.deepEqual([...list].sort(), list);
  assert.equal(new Set(list).size, 1000);
  for (const u of list) assert.equal(u.slice(0, 13), '018bcfe5-6800'); // no id is pushed into the future
  const counter = u => parseInt(u.slice(15, 18), 16);
  assert.equal(counter(list[1]) - counter(list[0]), 1);
  assert.ok(counter(list[999]) <= 4095);
});
test('check a UUID: RFC 9562 example values (v1 and v7 both hold 22 Feb 2022 19:22:22 UTC)', () => {
  assert.deepEqual(app.inspect('C232AB00-9414-11EC-B3C8-9F6BDECED846'), { version: 'v1 (time and MAC address)', variant: 'RFC 9562 (the standard one)', time: '2022-02-22T19:22:22.000Z' });
  assert.equal(app.inspect('017F22E2-79B0-7CC3-98C4-DC0C0C07398F').time, '2022-02-22T19:22:22.000Z');
  assert.equal(app.inspect('{919108f7-52d1-4320-9bac-f847db4148a8}').version, 'v4 (random)');
  assert.equal(app.inspect('00000000-0000-0000-0000-000000000000').version, 'nil UUID (all zeros)');
  const r = app.spec.compute({ count: '1', version: '4', upper: false, nohyphen: false, check: 'urn:uuid:017f22e279b07cc398c4dc0c0c07398f' });
  assert.equal(r.items[5].value, '2022-02-22T19:22:22.000Z');
  assert.throws(() => app.inspect('not-a-uuid'), /not a UUID/);
  assert.throws(() => app.inspect('017F22E2-79B0-7CC3-98C4-DC0C0C07398'), /not a UUID/);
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
