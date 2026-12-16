const test = require('node:test');
const assert = require('node:assert/strict');
const { fromOctal, fromSymbolic, toSymbolic, toOctal, spec } = require('./logic.js');
test('755 round trip', () => { assert.equal(toSymbolic(fromOctal('755')), 'rwxr-xr-x'); assert.equal(toOctal(fromSymbolic('rwxr-xr-x')), '755'); });
test('special bits', () => { assert.equal(toSymbolic(fromOctal('4755')), 'rwsr-xr-x'); assert.equal(toSymbolic(fromOctal('1777')), 'rwxrwxrwt'); assert.equal(toSymbolic(fromOctal('2640')), 'rw-r-S---'); assert.equal(toOctal(fromSymbolic('drwxrwsr-x')), '2775'); });
test('errors', () => { assert.throws(() => fromOctal('8'), /Octal/); assert.throws(() => fromSymbolic('rwx'), /Symbolic/); });
test('command quoting and warning', () => { const r = spec.compute({ value: '666', file: "my file" }); assert.equal(r.items[2].value, "chmod 666 'my file'"); assert.match(r.note, /everyone/); });
