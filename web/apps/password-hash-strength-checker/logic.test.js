const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const run = o => app.spec.compute(Object.assign({ pw: 'abc', hash: 'custom', cost: '10', gpus: '1', speed: '1000' }, o));

test('3 lower-case letters at 1,000 guesses a second: 26³ = 17,576 guesses, 8.8 s on average, 18 s at worst', () => {
  const r = run({});
  assert.equal(r.items[3].value, '17,576');
  assert.equal(r.items[0].value, '8.8 seconds'); // 17,576 / 2 / 1,000 = 8.788 s
  assert.equal(r.items[2].value, '18 seconds'); // 17.576 s
  assert.match(r.items[1].value, /^Very weak/);
});

test('8 random lower-case letters: 210 days against bcrypt cost 10, under a second against MD5', () => {
  // 26^8 = 208,827,064,576; half is 104,413,532,288. bcrypt cost 10 = 184,000 / 2^5 = 5,750 a second.
  // 104,413,532,288 / 5,750 = 18,158,875 s = 210.2 days; worst case 420 days = 1.15 years.
  const r = run({ pw: 'kqzvbmwx', hash: 'bcrypt' });
  assert.equal(r.items[0].value, '210 days');
  assert.equal(r.items[2].value, '1.2 years');
  assert.equal(r.items[3].value, '208,827,064,576');
  const md5 = r.table.rows.find(x => x[0] === 'MD5');
  assert.deepEqual(md5.slice(2), ['less than a second', '1.3 seconds']); // 208,827,064,576 / 164.1e9 = 1.27 s
});

test('word + symbol + digits is found by a word-list attack, common passwords at once', () => {
  // "pakistan" is word 3; capital first ×2; "@123" = 10³ × 33 × 4 positions for the symbol = 132,000; 3 × 2 × 132,000 = 792,000
  const r = run({ pw: 'Pakistan@123', hash: 'md5' });
  assert.equal(r.items[3].value, '792,000');
  assert.match(r.items[4].value, /the word "pakistan" plus "@123"/);
  assert.equal(r.items[0].value, 'less than a second');
  assert.equal(run({ pw: 'password1' }).items[3].value, '12');
  // passphrase: 7,776^4 = 3.66 × 10^15 guesses; half / (8 × 164.1e9) = 1,392 s = 23 minutes
  assert.equal(run({ pw: 'correct horse battery staple', hash: 'md5', gpus: '8' }).items[0].value, '23 minutes');
});

test('more GPUs and a higher bcrypt cost change the time in proportion; huge times stay finite', () => {
  const one = run({ pw: 'kqzvbmwx', hash: 'bcrypt', cost: '11' });
  assert.equal(one.items[0].value, '1.2 years'); // twice 210 days = 420 days
  const many = run({ pw: 'kqzvbmwx', hash: 'bcrypt', cost: '10', gpus: '10' });
  assert.equal(many.items[0].value, '21 days');
  const long = run({ pw: 'Zq8!vR2#mW9$kL4@pX7&nB5*tY3^', hash: 'ntlm' });
  assert.match(long.items[0].value, /^about 10\^\d+ years$/);
  assert.equal(app.duration(Math.log10(59.96)), '1 minute');
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => run({ pw: '' }), /Type a password/);
  assert.throws(() => run({ pw: 'a'.repeat(129) }), /at most 128/);
  assert.throws(() => run({ cost: '3' }), /at least 4/);
  assert.throws(() => run({ gpus: '0' }), /at least 1/);
  assert.throws(() => run({ speed: 'fast' }), /valid number/);
  assert.throws(() => run({ hash: 'rot13' }), /Choose a valid hash type/);
});
