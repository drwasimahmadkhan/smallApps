const test = require('node:test');
const assert = require('node:assert/strict');
const { fromOctal, fromSymbolic, toSymbolic, toOctal, spec } = require('./logic.js');
test('755 round trip', () => { assert.equal(toSymbolic(fromOctal('755')), 'rwxr-xr-x'); assert.equal(toOctal(fromSymbolic('rwxr-xr-x')), '755'); });
test('special bits', () => { assert.equal(toSymbolic(fromOctal('4755')), 'rwsr-xr-x'); assert.equal(toSymbolic(fromOctal('1777')), 'rwxrwxrwt'); assert.equal(toSymbolic(fromOctal('2640')), 'rw-r-S---'); assert.equal(toOctal(fromSymbolic('drwxrwsr-x')), '2775'); });
test('errors', () => { assert.throws(() => fromOctal('8'), /Octal/); assert.throws(() => fromSymbolic('rwx'), /Symbolic/); });
test('command quoting and warning', () => { const r = spec.compute({ value: '666', file: "my file" }); assert.equal(r.items[2].value, "chmod 666 'my file'"); assert.match(r.note, /everyone/); });
test('letters form and folder wording', () => {
  const { ugo } = require('./logic.js');
  assert.equal(ugo(fromOctal('754')), 'u=rwx,g=rx,o=r');
  assert.equal(ugo(fromOctal('600')), 'u=rw,g=,o=');
  const r = spec.compute({ value: 'rwxr-x---', file: 'docs', kind: 'folder' });
  assert.equal(r.items[0].value, '750');
  assert.deepEqual(r.table.rows[1], ['Group', 'list files, enter the folder']);
  assert.throws(() => spec.compute({ value: '', file: 'x', kind: 'file' }), /Enter permissions/);
});
test('special bits in the letters form, sticky /tmp note, file type check and safe quoting', () => {
  const { ugo, shellName } = require('./logic.js');
  // 4755: setuid on top of rwxr-xr-x; 1777 is /tmp
  assert.equal(ugo(fromOctal('4755')), 'u=rwxs,g=rx,o=rx');
  assert.equal(ugo(fromOctal('1777')), 'u=rwx,g=rwx,o=rwxt');
  const tmp = spec.compute({ value: '1777', file: '/tmp', kind: 'folder' });
  assert.match(tmp.note, /sticky bit stops them deleting/);
  assert.throws(() => fromSymbolic('zrwxr-xr-x'), /file type/);
  assert.equal(toOctal(fromSymbolic('-rw-r--r--')), '644');
  assert.equal(shellName('a;rm -rf x'), "'a;rm -rf x'");
  assert.equal(shellName('-weird'), '-- -weird');
  assert.equal(shellName('dir/file-1.txt'), 'dir/file-1.txt');
  assert.throws(() => spec.compute({ value: '755', file: 'x', kind: 'socket' }), /file or folder/);
});
