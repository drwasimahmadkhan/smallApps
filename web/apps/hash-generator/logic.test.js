const test = require('node:test');
const assert = require('node:assert/strict');
const { hashAll, md5, toHex, spec } = require('./logic.js');

test('FIPS 180 vectors for "abc"', async () => {
  const r = await hashAll('abc', 'hex');
  assert.equal(r[1].value, 'a9993e364706816aba3e25717850c26c9cd0d89d');
  assert.equal(r[2].value, 'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad');
});
test('RFC 1321 MD5 vectors', () => {
  const h = s => toHex(md5(new TextEncoder().encode(s)));
  assert.equal(h(''), 'd41d8cd98f00b204e9800998ecf8427e');
  assert.equal(h('abc'), '900150983cd24fb0d6963f7d28e17f72');
  assert.equal(h('message digest'), 'f96b697d7cb7938d525a2f31aaf161d0');
  assert.equal(h('12345678901234567890123456789012345678901234567890123456789012345678901234567890'), '57edf4a22be3c955ac49da2e2107b67a');
});
test('unicode is hashed as utf-8', async () => {
  const r = await hashAll('é', 'hex');
  assert.equal(r[2].value, require('crypto').createHash('sha256').update('é', 'utf8').digest('hex'));
});
test('base64 and upper-case output', async () => {
  assert.equal((await hashAll('', 'base64'))[2].value, '47DEQpj8HBSa+/TImW+5JCeuQeRkm5NMpJWZG3hSuFU=');
  assert.equal((await hashAll('abc', 'HEX'))[0].value, '900150983CD24FB0D6963F7D28E17F72');
});
test('expected hash is matched in any case', async () => {
  const r = await spec.compute({ text: 'abc', format: 'hex', expected: 'A9993E364706816ABA3E25717850C26C9CD0D89D' });
  assert.equal(r.items[0].value, 'Matches SHA-1');
  const miss = await spec.compute({ text: 'abd', format: 'hex', expected: '900150983cd24fb0d6963f7d28e17f72' });
  assert.match(miss.items[0].value, /^Does not match any of these hashes \(its length fits MD5/);
});
test('rejects an unknown output format', async () => {
  await assert.rejects(() => spec.compute({ text: 'a', format: 'binary', expected: '' }), /output format/);
});
test('expected hash: Base64 form, spaces and a length hint', async () => {
  // SHA-256("") in Base64 (RFC 4648 of e3b0c442...b855), checked while showing hex output.
  const b = await spec.compute({ text: '', format: 'hex', expected: '47DEQpj8HBSa+/TImW+5JCeuQeRkm5NMpJWZG3hSuFU=' });
  assert.equal(b.items[0].value, 'Matches SHA-256');
  // sha256sum style output split by spaces still matches (FIPS 180 "abc" vector).
  const sp = await spec.compute({ text: 'abc', format: 'base64', expected: 'ba7816bf 8f01cfea 414140de 5dae2223 b00361a3 96177a9c b410ff61 f20015ad' });
  assert.equal(sp.items[0].value, 'Matches SHA-256');
  // 32 hex characters = 128 bits = MD5 length, but a different text.
  const miss = await spec.compute({ text: 'abc', format: 'hex', expected: 'd41d8cd98f00b204e9800998ecf8427e' });
  assert.match(miss.items[0].value, /fits MD5/);
  const odd = await spec.compute({ text: 'abc', format: 'hex', expected: 'a9993e36' });
  assert.match(odd.items[0].value, /8 hex characters/);
});
test('table lists five algorithms with bit sizes and flags weak ones', async () => {
  const r = await spec.compute({ text: 'abc', format: 'hex', expected: '' });
  assert.deepEqual(r.table.rows.map(x => x[1]), ['128', '160', '256', '384', '512']);
  assert.match(r.table.rows[0][3], /broken for security/);
  assert.equal(r.table.rows[4][2].length, 128); // 512 bits = 128 hex digits
  await assert.rejects(() => spec.compute({ text: 'a', format: 'hex', expected: 'f'.repeat(300) }), /too long/);
});
