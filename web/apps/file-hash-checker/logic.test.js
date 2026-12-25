const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, extractHashes, command } = require('./logic.js');
const SETUP = '267c74f90b4f14a2185e9e718063c0a65e8063af99c9cd4914ea6c5d8c478806';
const PORT = '0bd203ba6c5c6f1323882be66d351e5f87ad2d02b59e6705642c8f1c75360c27';
const sums = `${SETUP}  smallapps-setup-1.4.2.exe\n${PORT} *smallapps-portable-1.4.2.zip`;
const base = { published: sums, sumsFile: '', name: 'smallapps-setup-1.4.2.exe', os: 'windows',
  mine: `SHA256 hash of C:\\Users\\Ali\\Downloads\\smallapps-setup-1.4.2.exe:\n${SETUP}\nCertUtil: -hashfile command completed successfully.` };
const run = o => spec.compute(Object.assign({}, base, o));

test('certutil output against a two-line SHA256SUMS list: the line for the named file matches', () => {
  const r = run({});
  assert.equal(r.items[0].value, 'MATCH: your file is exactly the one published');
  assert.equal(r.items[3].value, SETUP);
  assert.deepEqual(r.table.rows.map(x => x[2]), ['Yes', 'No']);
  assert.match(r.text, /certutil -hashfile "%USERPROFILE%\\Downloads\\smallapps-setup-1\.4\.2\.exe" SHA256/);
});

test('reads the hash out of PowerShell, shasum, BSD, spaced-byte and upper-case output', () => {
  const ps = extractHashes(`Algorithm       Hash                Path\n---------       ----                ----\nSHA256          ${PORT.toUpperCase()}       C:\\Users\\Ali\\Downloads\\x.zip`);
  assert.deepEqual(ps, [{ hash: PORT, name: 'C:\\Users\\Ali\\Downloads\\x.zip', algo: 'SHA-256' }]);
  assert.deepEqual(extractHashes(`SHA256 (my file.dmg) = ${SETUP}`)[0].name, 'my file.dmg');
  assert.equal(extractHashes(`SHA256 hash of a.iso:\n${SETUP.match(/../g).join(' ')}`)[0].name, 'a.iso');
  assert.equal(extractHashes(SETUP.match(/..../g).join(' '))[0].hash, SETUP);
  assert.equal(extractHashes('d41d8cd98f00b204e9800998ecf8427e  empty.txt')[0].algo, 'MD5');
  assert.equal(run({ mine: SETUP.toUpperCase() }).items[0].value, 'MATCH: your file is exactly the one published');
});

test('mismatches say where they differ, or that the hash belongs to another file, or is another kind', () => {
  const bad = SETUP.slice(0, 9) + '0' + SETUP.slice(10); // character 10 changed from 'b' to '0'
  const r = run({ mine: bad });
  assert.equal(r.items[0].value, 'NO MATCH: do not open this file');
  assert.match(r.items[1].value, /^1 of 64 characters differ, first at character 10\./);
  const other = run({ mine: `${PORT}  smallapps-portable-1.4.2.zip` });
  assert.equal(other.items[0].value, 'NO MATCH for smallapps-setup-1.4.2.exe');
  assert.match(other.items[1].value, /belongs to smallapps-portable-1\.4\.2\.zip/);
  const sha1 = run({ mine: 'da39a3ee5e6b4b0d3255bfef95601890afd80709' });
  assert.equal(sha1.items[0].value, 'NO MATCH: different kinds of hash');
  assert.match(sha1.items[1].value, /Yours is SHA-1, the published one is SHA-256/);
});

test('no file name: the whole list is searched; a list from the opened file is used; commands for each computer', () => {
  assert.equal(run({ name: '', mine: PORT }).items[0].value, 'MATCH: it is smallapps-portable-1.4.2.zip in the list');
  assert.equal(run({ published: '', sumsFile: sums }).items[0].value, 'MATCH: your file is exactly the one published');
  const wait = run({ mine: '' });
  assert.equal(wait.items[0].value, "Waiting for your file's hash");
  assert.deepEqual(command('mac', 'my file.dmg', 'SHA-256'), ['Terminal:  shasum -a 256 ~/Downloads/my\\ file.dmg']);
  assert.deepEqual(command('linux', 'x.iso', 'SHA-512'), ['Terminal:  sha512sum ~/Downloads/x.iso']);
});

test('refuses missing or ambiguous hashes with a clear message', () => {
  assert.throws(() => run({ published: 'see website' }), /No hash found in the published text/);
  assert.throws(() => run({ name: 'other.exe' }), /none is called "other\.exe"/);
  assert.throws(() => run({ mine: `${SETUP}\n${PORT}` }), /more than one hash/);
  assert.throws(() => run({ os: 'amiga' }), /Choose a valid computer/);
});
test('file names with brackets or a hash name in them are read whole', () => {
  const h = '0123456789abcdef'.repeat(4);
  const name = line => extractHashes(line)[0].name;
  assert.equal(name(`${h}  setup (1).zip`), 'setup (1).zip');
  assert.equal(name(`${h} *app-sha256.zip`), 'app-sha256.zip');
  assert.equal(name(`SHA256 (setup (1).zip) = ${h}`), 'setup (1).zip');
  assert.equal(name(`SHA2-256(a.zip)= ${h}`), 'a.zip');
  assert.equal(name(`a.zip SHA256: ${h}`), 'a.zip');
  assert.equal(name(`${h} (SHA-256)`), null); // a label, not a file
  assert.equal(name(`Hash      : ${h}`), null); // Get-FileHash | Format-List
});
test('a second download, "setup (1).zip", is found in the list and its command is safe to paste', () => {
  const a = 'a'.repeat(64), b = 'b'.repeat(64);
  const r = spec.compute({ published: `${a}  setup (1).zip\n${b}  other.zip`, sumsFile: '', name: 'setup (1).zip', os: 'linux', mine: a });
  assert.match(r.items[0].value, /^MATCH: your file/);
  // A shell stops at a bare bracket, so each special character has a backslash.
  assert.deepEqual(command('linux', 'setup (1).zip', 'SHA-256'), ['Terminal:  sha256sum ~/Downloads/setup\\ \\(1\\).zip']);
  assert.deepEqual(command('mac', "Ali's $5 & co.zip", 'SHA-256'), ["Terminal:  shasum -a 256 ~/Downloads/Ali\\'s\\ \\$5\\ \\&\\ co.zip"]);
  assert.match(command('windows', 'a$b.zip', 'SHA-256')[1], /a`\$b\.zip"/);
});
