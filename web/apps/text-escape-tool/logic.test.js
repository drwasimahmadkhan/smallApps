const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');

const SAMPLE = 'Ali\'s "quote"\nPath: C:\\temp\tdone';
const run = (text, target, mode, wrap) => app.spec.compute({ text, target, mode: mode || 'escape', wrap: wrap === undefined ? true : wrap });

test('JSON and JavaScript escaping of quotes, backslash, newline and tab', () => {
  const j = run(SAMPLE, 'json');
  assert.equal(j.text, '"Ali\'s \\"quote\\"\\nPath: C:\\\\temp\\tdone"');
  assert.equal(j.items[0].value, '5');
  assert.equal(run(SAMPLE, 'jsSingle').text, '\'Ali\\\'s "quote"\\nPath: C:\\\\temp\\tdone\'');
  assert.equal(run(SAMPLE, 'jsDouble', 'escape', false).text, 'Ali\'s \\"quote\\"\\nPath: C:\\\\temp\\tdone');
});

test('SQL, MySQL and template literal rules', () => {
  assert.equal(run("O'Brien", 'sql').text, "'O''Brien'");
  assert.equal(run('it\'s a \\ "test"\n', 'mysql').text, "'it\\'s a \\\\ \\\"test\\\"\\n'");
  assert.equal(run('cost `${x}`\nok', 'jsTemplate').text, '`cost \\`\\${x}\\`\nok`');
  // NUL before a digit must not become an octal escape; line separator is escaped for old engines
  assert.equal(app.escape('\u00001\u2028', 'jsSingle').text, '\\x001\\u2028');
});

test('unescape undoes escape for every target (emoji, NUL, line separator, lone surrogate)', () => {
  const tricky = 'a\'b"c\\d\n\r\t`${e}` \u0000 1 \u2028 😀 \uD800 é';
  for (const t of ['json', 'jsSingle', 'jsDouble', 'jsTemplate', 'sql', 'mysql']) {
    if (t === 'mysql' || t === 'sql') {
      const plain = tricky.replace(/\uD800/, '');
      assert.equal(app.unescape(run(plain, t).text, t).text, plain, t);
    } else assert.equal(app.unescape(run(tricky, t).text, t).text, tricky, t);
  }
});

test('unescape reads common escape forms', () => {
  assert.equal(run('"\\u0041\\n"', 'json', 'unescape').text, 'A\n');
  assert.equal(run('\\x41\\u{1F600}\\0', 'jsSingle', 'unescape').text, 'A😀\0');
  assert.equal(run("'it''s'", 'sql', 'unescape').text, "it's");
  assert.equal(run('100\\%', 'mysql', 'unescape').text, '100\\%');
});

test('refuses text that cannot be unescaped, with a friendly message', () => {
  assert.throws(() => run('bad "quote', 'json', 'unescape'), /not a valid JSON string/);
  assert.throws(() => run("it's", 'sql', 'unescape'), /not doubled/);
  assert.throws(() => run('\\x4', 'jsSingle', 'unescape'), /two hex digits/);
  assert.throws(() => run('\\1', 'jsDouble', 'unescape'), /octal escape/);
  assert.throws(() => run('abc\\', 'jsDouble', 'unescape'), /lone backslash/);
  assert.throws(() => run('x', 'python'), /Choose what to escape/);
});
