const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');

test('matches the RFC 4648 test vectors', () => {
  const v = { '': '', f: 'Zg==', fo: 'Zm8=', foo: 'Zm9v', foob: 'Zm9vYg==', fooba: 'Zm9vYmE=', foobar: 'Zm9vYmFy' };
  for (const [s, b] of Object.entries(v)) { assert.equal(app.encode(s), b); assert.equal(app.decode(b), s); }
});
test('Unicode round trip matches Buffer', () => {
  for (const s of ['hello world', 'سلام 👋', 'é']) {
    assert.equal(app.encode(s), Buffer.from(s, 'utf8').toString('base64'));
    assert.equal(app.decode(app.encode(s)), s);
  }
});
test('url-safe round trip has no + / =', () => { const e = app.encode('??>>', true); assert.equal(e, 'Pz8-Pg'); assert.equal(app.decode(e), '??>>'); });
test('binary data is shown as hex instead of failing', () => {
  const r = app.spec.compute({ mode: 'decode', urlsafe: false, input: '/w==' });
  assert.equal(r.text, 'ff'); assert.equal(r.items[1].value, 'Binary (shown as hex bytes)');
});
test('encode reports sizes', () => {
  const r = app.spec.compute({ mode: 'encode', urlsafe: false, input: 'é' });
  assert.equal(r.text, 'w6k='); assert.equal(r.items[0].value, '2 bytes');
});
test('rejects garbage, bad length, padding in the middle and empty input', () => {
  assert.throws(() => app.decode('abc$'), /not valid Base64/);
  assert.throws(() => app.decode('A'), /length/);
  assert.throws(() => app.decode('QQ==QQ=='), /only appear at the end/);
  assert.throws(() => app.spec.compute({ mode: 'decode', input: '  ' }), /Paste some Base64/);
});

test('re-audit: wrong padding is refused, data: URLs are accepted, binary size is reported in bytes', () => {
  assert.throws(() => app.decode('Zm9v='), /padding does not match/); // 'foo' needs no padding
  assert.throws(() => app.decode('Zg==='), /padding does not match/);
  assert.equal(app.decode('Zg=='), 'f');
  assert.equal(app.decode('Zg'), 'f'); // unpadded (URL-safe style) is fine
  const r = app.spec.compute({ mode: 'decode', urlsafe: false, input: 'data:text/plain;base64,SGVsbG8=' });
  assert.equal(r.text, 'Hello');
  assert.match(r.note, /data: URL prefix was removed/);
  const b = app.spec.compute({ mode: 'decode', urlsafe: false, input: 'AAH/' }); // bytes 00 01 ff
  assert.equal(b.text, '00 01 ff');
  assert.deepEqual(b.items[2], { label: 'Hex shown', value: '3 bytes' });
});
