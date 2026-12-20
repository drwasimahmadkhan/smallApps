const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const check = (pw, personal, speed) => app.spec.compute({ pw, personal: personal || '', speed: speed || 'slow' });

test('random 12 characters from all four sets: 12 × log2(95) = 78.8 bits, 95^12 ≈ 5.4 × 10^23', () => {
  const r = check('kQ7#vX9!pL2m');
  assert.equal(r.items[0].value, 'Very strong');
  assert.equal(r.items[1].value, 'about 10^23 (78.8 bits)');
  assert.equal(r.items[3].value, '12 characters from a set of 95');
  assert.equal(r.items[4].value, 'none found');
});

test('Pakistan@123 by hand: word "pakistan" (3rd on the list) × 2 for the capital × 95 for "@" × 60 for the run 123 = 34,200 guesses', () => {
  const r = check('Pakistan@123');
  assert.equal(r.items[1].value, '34,200');
  assert.equal(r.items[0].value, 'Weak'); // 10^4.5 guesses
  assert.equal(r.items[2].value, '1 second'); // 34,200 / 2 / 10,000 a second = 1.7 s
  assert.ok(r.table.rows.some(x => /straight sequence/.test(x[0])) && r.table.rows.some(x => /most predictable shape/.test(x[0])));
});

test('personal details, years, repeats, look-alikes and passphrases', () => {
  // with "Ayesha" listed: 10 × 2 (capital) for the name × 10 for "1998" (also listed) = 200; without it: rank 15 × 2 × 90 (a year) = 2,700
  assert.equal(check('Ayesha1998', 'Ayesha, 1998').items[1].value, '200');
  assert.equal(check('Ayesha1998').items[1].value, '2,700');
  assert.ok(!check('Ayesha1998', 'Ayesha, 1998').table.rows.some(x => /look-alikes/.test(x[0])), 'digits of a listed year are not a l33t swap');
  assert.equal(check('aaaaaaaaaa').items[1].value, '260'); // 26 × 10
  assert.equal(check('kQ7#kQ7#').items[1].value, '162,901,250'); // a repeated block costs one block: 95^4 × 2 repeats
  assert.equal(check('qwertyqwertyqwerty').items[0].value, 'Very weak');
  assert.ok(check('P@ssw0rd').table.rows.some(x => /look-alikes/.test(x[0])));
  assert.equal(check('password').items[0].value, 'Very weak');
  // 4 words: 4 × log2(7,776) + 2 = 53.7 bits; 7,776^4 × 4 / 2 / 10^10 a second = 731,000 s = 8 days
  const p = check('correct horse battery staple', '', 'leak');
  assert.equal(p.items[1].value, 'about 10^16 (53.7 bits)');
  assert.equal(p.items[2].value, '8 days');
  assert.match(check('03001234567').table.rows.map(x => x[0]).join(' '), /Pakistani mobile number/);
  assert.match(check('4210112345678').table.rows.map(x => x[0]).join(' '), /CNIC/);
  assert.equal(app.duration(59), '59 seconds');
  assert.equal(app.duration(90000), '1 day');
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => check(''), /Type a password/);
  assert.throws(() => check('x'.repeat(129)), /at most 128/);
  assert.throws(() => check('abc', '', 'quantum'), /Choose a valid attack type/);
  assert.throws(() => check('abc', Array.from({ length: 21 }, (_, i) => 'word' + i).join(',')), /at most 20/);
});
