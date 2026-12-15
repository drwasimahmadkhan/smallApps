const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
test('matches Buffer for ASCII and Unicode', () => {
  for (const s of ['', 'f', 'fo', 'foo', 'hello world', 'سلام 👋', 'é']) {
    assert.equal(app.encode(s), Buffer.from(s, 'utf8').toString('base64'));
    assert.equal(app.decode(app.encode(s)), s);
  }
});
test('url-safe round trip', () => { const e = app.encode('??>>', true); assert.ok(!/[+/=]/.test(e)); assert.equal(app.decode(e), '??>>'); });
test('rejects garbage', () => { assert.throws(() => app.decode('abc$'), /not valid Base64/); assert.throws(() => app.decode('A'), /length/); });
