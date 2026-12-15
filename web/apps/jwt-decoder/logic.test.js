const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const tok = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIiwibmFtZSI6IkpvaG4gRG9lIiwiaWF0IjoxNTE2MjM5MDIyfQ.sig';
test('decodes header and payload', () => {
  const d = app.decode(tok);
  assert.equal(d.header.alg, 'HS256'); assert.equal(d.payload.name, 'John Doe');
});
test('expiry status', () => {
  assert.equal(app.timeInfo({ exp: 100 }, 200).status, 'Expired');
  assert.equal(app.timeInfo({ exp: 300 }, 200).status, 'Not expired');
  assert.equal(app.timeInfo({ nbf: 300 }, 200).status, 'Not yet valid');
});
test('rejects non-JWT', () => { assert.throws(() => app.decode('abc'), /three parts/); });
