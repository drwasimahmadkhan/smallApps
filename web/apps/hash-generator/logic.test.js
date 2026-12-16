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
  assert.equal(miss.items[0].value, 'Does not match any of these hashes');
});
test('rejects an unknown output format', async () => {
  await assert.rejects(() => spec.compute({ text: 'a', format: 'binary', expected: '' }), /output format/);
});
