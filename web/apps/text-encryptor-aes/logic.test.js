const test = require('node:test');
const assert = require('node:assert/strict');
const nodeCrypto = require('crypto');
const app = require('./logic.js');

test('matches an independent reference: Node crypto PBKDF2-SHA-256 (600,000) + AES-256-GCM with the same salt and nonce', async () => {
  const salt = Uint8Array.from({ length: 16 }, (_, i) => i), iv = Uint8Array.from({ length: 12 }, (_, i) => 100 + i);
  const key = nodeCrypto.pbkdf2Sync('pässwörd 1', Buffer.from(salt), 600000, 32, 'sha256');
  const c = nodeCrypto.createCipheriv('aes-256-gcm', key, Buffer.from(iv));
  const ct = Buffer.concat([c.update('Salaam, 1,25,000 rupees', 'utf8'), c.final(), c.getAuthTag()]);
  const expected = 'SA-AES1:' + Buffer.concat([Buffer.from(salt), Buffer.from(iv), ct]).toString('base64');
  assert.equal(await app.encryptWith('Salaam, 1,25,000 rupees', 'pässwörd 1', salt, iv), expected);
  assert.equal(await app.decrypt(expected, 'pässwörd 1'), 'Salaam, 1,25,000 rupees');
});

test('round trip through the form, with Urdu text and line breaks; each encryption differs', async () => {
  const text = 'سلام دنیا\nLine two ✓';
  const a = await app.spec.compute({ mode: 'encrypt', text, password: 'mango-river-lamp-47' });
  const b = await app.spec.compute({ mode: 'encrypt', text, password: 'mango-river-lamp-47' });
  assert.notEqual(a.text, b.text);
  assert.ok(a.text.startsWith('SA-AES1:'));
  // 16 salt + 12 nonce + UTF-8 bytes + 16 tag, in Base64
  const bytes = Buffer.byteLength(text, 'utf8');
  assert.equal(a.text.length, 8 + Math.ceil((16 + 12 + bytes + 16) / 3) * 4);
  const d = await app.spec.compute({ mode: 'decrypt', text: '  ' + a.text.slice(0, 40) + '\n' + a.text.slice(40) + '\n', password: 'mango-river-lamp-47' });
  assert.equal(d.text, text);
  assert.equal(d.items[1].value, 'Password correct and text unchanged (GCM tag verified)');
});

test('short password gets a warning but still works', async () => {
  const r = await app.spec.compute({ mode: 'encrypt', text: 'hi', password: 'abc123' });
  assert.equal(r.items[3].value, 'Only 6 characters: someone with the text could guess it. Use 4 or more random words.');
  assert.equal((await app.spec.compute({ mode: 'decrypt', text: r.text, password: 'abc123' })).text, 'hi');
});

test('bad input is refused with a friendly message', async () => {
  const box = await app.encrypt('secret', 'right password');
  await assert.rejects(app.spec.compute({ mode: 'decrypt', text: box, password: 'Right password' }), /Wrong password/);
  const bytes = Buffer.from(box.slice(8), 'base64'); bytes[30] ^= 1;
  await assert.rejects(app.spec.compute({ mode: 'decrypt', text: 'SA-AES1:' + bytes.toString('base64'), password: 'right password' }), /was changed/);
  await assert.rejects(app.spec.compute({ mode: 'decrypt', text: box.slice(0, 30), password: 'right password' }), /damaged|too short/);
  await assert.rejects(app.spec.compute({ mode: 'decrypt', text: 'hello there', password: 'x' }), /should start with SA-AES1:/);
  await assert.rejects(app.spec.compute({ mode: 'decrypt', text: 'SA-AES1:@@@@', password: 'x' }), /damaged/);
  await assert.rejects(app.spec.compute({ mode: 'encrypt', text: 'abc', password: '' }), /Enter a password/);
  await assert.rejects(app.spec.compute({ mode: 'encrypt', text: '   ', password: 'abc' }), /text to encrypt/);
  await assert.rejects(app.spec.compute({ mode: 'encrypt', text: box, password: 'abc' }), /already encrypted/);
  await assert.rejects(app.spec.compute({ mode: 'shred', text: 'a', password: 'b' }), /encrypt or decrypt/);
});
