const test = require('node:test');
const assert = require('node:assert/strict');
const { build, wrap, parseIssues, spec } = require('./logic.js');
const base = { type: 'fix', scope: '', subject: 'stop crash on empty cart', body: '', breaking: false, breakingNote: '', issues: '', width: '72' };

test('defaults: header, 72-column body, bullets and Closes footer', () => {
  const d = {}; spec.inputs.forEach(i => { d[i.id] = i.value; });
  const r = build(d);
  // "feat(auth): " is 12 characters; "add login with SMS one-time code" is 3+5+4+3+8+4 letters + 5 spaces = 32 -> 44
  assert.equal(r.header, 'feat(auth): add login with SMS one-time code');
  assert.equal(r.length, 44);
  // 'sent' ends at column 70; adding ' by' would make 73, so the line breaks there
  assert.equal(r.message, 'feat(auth): add login with SMS one-time code\n\n' +
    'Users in areas with weak data can now sign in with a 6-digit code sent\nby SMS instead of an email link.\n\n' +
    '- codes expire after 5 minutes\n- 3 wrong tries lock the code\n\nCloses #42');
  assert.equal(r.bump, 'minor (0.x.0)');
  assert.equal(spec.compute(d).items[2].value, 'All good');
});

test('wrapping keeps bullets with a hanging indent and long words whole', () => {
  assert.equal(wrap('- aaaa bbbb cccc', 10), '- aaaa\n  bbbb\n  cccc');
  assert.equal(wrap('one two\nthree', 50), 'one two three');
  assert.equal(wrap('see https://example.com/a/very/long/link ok', 10), 'see\nhttps://example.com/a/very/long/link\nok');
  assert.equal(wrap('a\n\n\n\nb', 72), 'a\n\nb');
});

test('breaking changes: ! in the header, footer note, major bump', () => {
  const r = build({ ...base, type: 'refactor', scope: 'api', subject: 'rename user id field', breaking: true, breakingNote: 'userId is now user_id in every response.' });
  assert.equal(r.header, 'refactor(api)!: rename user id field');
  assert.equal(r.message, 'refactor(api)!: rename user id field\n\nBREAKING CHANGE: userId is now user_id in every response.');
  assert.equal(r.bump, 'major (x.0.0)');
  assert.equal(build({ ...base, type: 'docs' }).bump, 'none (no release)');
  assert.equal(build({ ...base, type: 'perf' }).bump, 'patch (0.0.x)');
});

test('style checks: full stop, capital, past tense, length', () => {
  const r = build({ ...base, subject: 'Fixed the crash.' });
  assert.deepEqual(r.checks.map(c => c[1]), ['OK', 'Fix', 'Fix', 'Fix']);
  assert.match(r.checks[3][2], /"fix …" instead of "Fixed …"/);
  assert.equal(build({ ...base, subject: 'API returns 404 for missing user' }).checks[2][1], 'OK'); // acronym, not sentence case
  const long = build({ ...base, subject: 'x'.repeat(70) });
  assert.equal(long.length, 75);
  assert.equal(long.checks[0][1], 'Fix');
});

test('issues and the git command', () => {
  assert.deepEqual(parseIssues('12, #15  org/repo#7'), ['#12', '#15', 'org/repo#7']);
  const r = build({ ...base, subject: "don't crash", body: 'Line one.', issues: '3' });
  assert.equal(r.command, "git commit -m 'fix: don'\\''t crash' -m 'Line one.' -m 'Closes #3'");
});

test('refuses bad input with friendly messages', () => {
  assert.throws(() => build({ ...base, subject: '   ' }), /short description/);
  assert.throws(() => build({ ...base, type: 'feature' }), /commit type/);
  assert.throws(() => build({ ...base, scope: 'my scope' }), /no spaces/);
  assert.throws(() => build({ ...base, issues: 'abc' }), /not an issue number/);
  assert.throws(() => build({ ...base, width: '20' }), /at least 50/);
  assert.throws(() => build({ ...base, width: '0x48' }), /valid number/);
});
