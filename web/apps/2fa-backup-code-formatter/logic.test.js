const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, parseCodes, parseUsed, groupSize } = require('./logic.js');
const codes = '1. 4829 1735\n2. 9046 2281\n3. 3317 6420\n4. 7754 0198\n5. 2063 5579\n6. 6191 8832\n7. 5528 3046\n8. 8810 7263\n9. 1375 9904\n10. 0642 4417';
const base = { codes, service: 'Google', account: 'ali@example.com', used: '', group: 'auto', columns: '2', date: '2026-12-17' };

test('ten numbered Google codes are cleaned, numbered 01-10 and laid out in two columns of five', () => {
  const r = spec.compute(base);
  assert.deepEqual(r.items.map(i => i.value), ['10', '10 of 10', '8 characters, shown in groups of 4', 'All codes look alike']);
  const t = r.text.split('\n');
  assert.deepEqual(t.slice(0, 3), ['BACKUP CODES: Google', 'Account: ali@example.com', 'Made: 2026-12-17']);
  assert.equal(t[5], '[ ] 01  4829 1735    [ ] 06  6191 8832');
  assert.equal(t[9], '[ ] 05  2063 5579    [ ] 10  0642 4417');
});

test('used codes by number, range or the code itself are ticked and counted', () => {
  const r = spec.compute(Object.assign({}, base, { used: '2, 4-5, 0642-4417', columns: '1' }));
  assert.equal(r.items[1].value, '6 of 10');
  assert.deepEqual(r.table.rows.filter(x => x[2] === 'Yes').map(x => x[0]), ['2', '4', '5', '10']);
  assert.ok(r.text.includes('[x] 02  9046 2281 (used)'));
  assert.equal(r.text.split('\n')[6], '[x] 02  9046 2281 (used)'); // one column: one code per line
});

test('other layouts: comma, tab and wide-space separated, hyphenated GitHub codes in groups of 5, duplicates and odd lengths flagged', () => {
  assert.deepEqual(parseCodes('aaaa1111, bbbb2222\tcccc3333   dddd4444'), ['aaaa1111', 'bbbb2222', 'cccc3333', 'dddd4444']);
  const gh = spec.compute(Object.assign({}, base, { codes: 'a1b2c-3d4e5\nf6g7h-8i9j0\na1b2c-3d4e5', account: '' }));
  assert.deepEqual(gh.table.rows.map(x => x[1]), ['a1b2c 3d4e5', 'f6g7h 8i9j0']);
  assert.equal(gh.items[3].value, '1 duplicate removed');
  assert.ok(!gh.text.includes('Account:'));
  const odd = spec.compute(Object.assign({}, base, { codes: '11112222\n33334444\n5555666677778888' }));
  assert.match(odd.items[3].value, /code 3 has a different length from the rest \(8\)/);
  assert.equal(groupSize('auto', 7), 0);
  assert.equal(groupSize('3', 9), 3);
});

test('few codes left: highlighted with advice to make new ones', () => {
  const r = spec.compute(Object.assign({}, base, { used: '1-8' }));
  assert.equal(r.items[1].value, '2 of 10');
  assert.equal(r.items[1].highlight, true);
  assert.match(r.note, /Only a few codes are left/);
  assert.equal(parseUsed('', ['abcd']).size, 0);
});

test('refuses things that are not backup codes with a clear message', () => {
  assert.throws(() => spec.compute(Object.assign({}, base, { codes: '1234 5678\nabc$def9' })), /Line 2: "abc\$def9" is not a backup code/);
  assert.throws(() => spec.compute(Object.assign({}, base, { codes: '12' })), /has 2 characters/);
  assert.throws(() => spec.compute(Object.assign({}, base, { codes: '  \n ' })), /at least one backup code/);
  assert.throws(() => spec.compute(Object.assign({}, base, { used: '11' })), /not one of your codes or a code number from 1 to 10/);
  assert.throws(() => spec.compute(Object.assign({}, base, { used: '5-3' })), /not a valid number or range/);
  assert.throws(() => spec.compute(Object.assign({}, base, { columns: '3' })), /Choose a valid number of columns/);
});
