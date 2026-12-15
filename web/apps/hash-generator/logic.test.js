const test = require('node:test');
const assert = require('node:assert/strict');
const { hashAll } = require('./logic.js');
test('known vectors', async () => {
  const r = await hashAll('abc', 'hex');
  assert.equal(r[0].value, 'a9993e364706816aba3e25717850c26c9cd0d89d');
  assert.equal(r[1].value, 'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad');
});
test('unicode is hashed as utf-8', async () => {
  const r = await hashAll('é', 'hex');
  assert.equal(r[1].value, require('crypto').createHash('sha256').update('é', 'utf8').digest('hex'));
});
test('base64 output', async () => { const r = await hashAll('', 'base64'); assert.equal(r[1].value, '47DEQpj8HBSa+/TImW+5JCeuQeRkm5NMpJWZG3hSuFU='); });
