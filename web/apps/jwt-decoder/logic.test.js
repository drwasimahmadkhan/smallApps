const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const tok = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIiwibmFtZSI6IkpvaG4gRG9lIiwiaWF0IjoxNTE2MjM5MDIyfQ.sig';
// header {"alg":"none"}, payload {"sub":"a","exp":1700000000} (exp = 2023-11-14T22:13:20Z)
const b64 = o => Buffer.from(JSON.stringify(o)).toString('base64url');
const expTok = b64({ alg: 'none' }) + '.' + b64({ sub: 'a', exp: 1700000000 }) + '.';

test('decodes the jwt.io sample header and payload', () => {
  const d = app.decode(tok);
  assert.equal(d.header.alg, 'HS256'); assert.equal(d.payload.name, 'John Doe'); assert.equal(d.payload.iat, 1516239022);
});
test('expiry status and remaining time', () => {
  assert.equal(app.timeInfo({ exp: 100 }, 200).status, 'Expired');
  assert.equal(app.timeInfo({ exp: 300 }, 200).status, 'Not expired');
  assert.equal(app.timeInfo({ nbf: 300 }, 200).status, 'Not yet valid');
  assert.equal(app.span(90061), '1 day 1 h');
});
test('check at a fixed time: exp 2023-11-14T22:13:20Z', () => {
  const before = app.spec.compute({ token: expTok, at: '2023-11-14T20:13', leeway: '0' });
  assert.equal(before.items[0].value, 'Not expired');
  assert.deepEqual(before.items.slice(2).map(i => i.value), ['2023-11-14T22:13:20Z', '2 h']);
  const after = app.spec.compute({ token: expTok, at: '2023-11-15T22:13', leeway: '0' });
  assert.equal(after.items[0].value, 'Expired');
});
test('leeway keeps a just-expired token valid', () => {
  assert.equal(app.timeInfo({ exp: 1000 }, 1030, 60).status, 'Not expired');
  assert.equal(app.timeInfo({ exp: 1000 }, 1030, 0).status, 'Expired');
});
test('a non-numeric exp does not crash', () => {
  const r = app.timeInfo({ exp: 'tomorrow' }, 0);
  assert.equal(r.status, 'Expiry claim is not a valid time');
  assert.equal(r.out[0].value, 'invalid ("tomorrow")');
});
test('rejects non-JWTs, bad JSON and bad check times', () => {
  assert.throws(() => app.decode('abc'), /three parts/);
  assert.throws(() => app.decode('a.b.c'), /not valid Base64url JSON/);
  assert.throws(() => app.spec.compute({ token: tok, at: 'tomorrow', leeway: '0' }), /YYYY-MM-DD/);
  assert.throws(() => app.spec.compute({ token: '', at: '', leeway: '0' }), /Paste a JWT/);
});
test('re-audit: "Bearer " prefix and line breaks are ignored; JWE, non-object headers and unreal check dates are refused', () => {
  assert.equal(app.decode('Bearer ' + tok.slice(0, 40) + '\n' + tok.slice(40)).payload.sub, '1234567890');
  assert.throws(() => app.decode('a.b.c.d.e'), /encrypted token \(JWE/);
  assert.throws(() => app.decode(b64(null) + '.' + b64({ sub: 'a' }) + '.'), /header is not a JSON object/);
  assert.throws(() => app.spec.compute({ token: expTok, at: '2023-02-30T10:00', leeway: '0' }), /not a real calendar date/);
  assert.throws(() => app.spec.compute({ token: expTok, at: '2023-11-14T24:30', leeway: '0' }), /not a real time of day/);
  assert.throws(() => app.spec.compute({ token: expTok, at: '', leeway: 'a minute' }), /valid number for Clock skew/);
});
