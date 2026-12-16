const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');

const defaults = Object.fromEntries(app.spec.inputs.map(i => [i.id, i.value]));

test('sample file: duplicate PORT, two bad keys, a missing key, warnings', () => {
  const r = app.spec.compute(defaults);
  assert.equal(r.items[0].value, '4 errors to fix');
  assert.equal(r.items[1].value, '6 keys on 7 lines');
  assert.equal(r.items[2].value, 'PORT (lines 3, 6)');
  assert.equal(r.items[3].value, 'REDIS_URL');
  assert.equal(r.items[4].value, '3');
  assert.deepEqual(r.table.rows, [
    ['3', 'PORT', 'Error', 'Duplicate: defined again on line 6 with a different value (the last one usually wins)'],
    ['3', 'PORT', 'Warning', 'Spaces around = break the file when a shell or Docker reads it'],
    ['5', 'API_KEY', 'Warning', 'The value looks like a placeholder; fill in the real one'],
    ['7', '2FA_SECRET', 'Error', 'Bad key name: it starts with a digit'],
    ['8', 'SMTP HOST', 'Error', 'Bad key name: it contains a space'],
    ['9', 'WELCOME_TEXT', 'Warning', 'The value has spaces but no quotes; quote it for shells and Docker'],
    ['10', 'DEBUG', 'Note', 'Empty value'],
    ['—', 'REDIS_URL', 'Error', 'Missing: it is in the required list but not in the file']
  ]);
});

test('cleaned copy keeps the last duplicate and comments out broken lines', () => {
  const r = app.spec.compute(defaults);
  assert.equal(r.text, ['# App settings', 'APP_NAME=Dukaan', 'DATABASE_URL="postgres://user:pass@localhost:5432/shop"', 'API_KEY=changeme', 'PORT=8080',
    '# FIXME 2FA_SECRET=abc', '# FIXME SMTP HOST=mail.example.com', 'WELCOME_TEXT=Hello there', 'DEBUG='].join('\n'));
  // values never appear in the problem table
  assert.ok(!JSON.stringify(r.table.rows).includes('pass@localhost'));
});

test('quotes, multi-line values, inline comments and export', () => {
  const p = app.parse('export A=1 # one\nB=\'x # y\'\nCERT="line1\nline2"\nNEXT=2\nC="abc\nD=4');
  const val = k => p.entries.find(e => e.key === k).value;
  assert.equal(val('A'), '1');
  assert.equal(val('B'), 'x # y');
  assert.equal(val('CERT'), 'line1\nline2');
  assert.equal(p.entries.find(e => e.key === 'NEXT').line, 5);
  assert.equal(val('D'), '4');
  assert.deepEqual(p.issues.map(x => [x.line, x.key, x.problem]), [[6, 'C', 'The double quote is never closed']]);
});

test('same value twice is still reported, and a clean file passes', () => {
  const r = app.spec.compute({ env: 'A=1\nA=1', required: '', extra: false, notes: true });
  assert.equal(r.table.rows[0][3], 'Duplicate: defined again on line 2 with the same value (the last one usually wins)');
  const ok = app.spec.compute({ env: 'APP=x\nPORT=1', required: 'APP=\nPORT=', extra: true, notes: true });
  assert.equal(ok.items[0].value, 'Looks good');
  assert.equal(ok.table, undefined);
  assert.deepEqual(app.requiredKeys('# example\nA=1\nexport B=\nC, D'), ['A', 'B', 'C', 'D']);
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => app.spec.compute({ ...defaults, env: '  \n ' }), /Paste the contents/);
  assert.throws(() => app.spec.compute({ ...defaults, required: 'GOOD\nbad-key' }), /"bad-key" in the required keys is not a valid key name/);
  const r = app.spec.compute({ env: 'JUSTTEXT\n=value', required: '', extra: false, notes: true });
  assert.deepEqual(r.table.rows.map(x => x[3]), ['No = sign: write it as KEY=value', 'The line starts with = and has no key']);
});
