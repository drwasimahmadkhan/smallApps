const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, build, findAll, mark, lineCol } = require('./logic.js');

test('two dates with groups, marked in the text', () => {
  const text = 'Due 2024-05 and 2025-12';
  const m = findAll(build('(\\d{4})-(\\d{2})', {}), text);
  assert.equal(m.length, 2);
  assert.equal(m[0].index, 4);
  assert.equal(m[1].index, 16);
  assert.deepEqual(m[1].groups, ['2025', '12']);
  assert.equal(mark(text, m), 'Due ⟦2024-05⟧ and ⟦2025-12⟧');
});

test('line and column of each match, flags and named groups', () => {
  assert.deepEqual(lineCol('ab\ncd\nef', 7), { line: 3, col: 2 });
  const r = spec.compute({ pattern: '^(?<w>[a-z]+)$', i: true, m: true, s: false, u: false, text: 'Hello\nworld 1\nBye', replace: '' });
  assert.equal(r.items[0].value, '2');                    // "world 1" has a space and a digit
  assert.equal(r.items[1].value, '1 (named: w)');
  assert.equal(r.items[2].value, '/gim');
  assert.deepEqual(r.table.rows[1], [2, 14, '3:1', 'Bye', '$1=Bye  w=Bye']);
});

test('replace preview with numbered and named groups (defaults)', () => {
  const d = {}; spec.inputs.forEach(i => { d[i.id] = i.value; });
  const r = spec.compute(d);
  assert.equal(r.items[0].value, '3');
  assert.match(r.text, /After replace:\n\nInvoice 03\/15\/2024 paid\.\nNext due 04\/15\/2024; final 01\/31\/2025\./);
  // line 2 starts at index 25; "Next due 2024-04-15; final " is 27 characters, so column 28
  assert.deepEqual(r.table.rows[2].slice(0, 4), [3, 52, '2:28', '2025-01-31']);
});

test('no match and empty matches are handled', () => {
  const r = spec.compute({ pattern: 'xyz', text: 'abc', replace: '' });
  assert.equal(r.items[0].value, 'No match');
  assert.equal(r.table, undefined);
  assert.equal(r.items[1].value, '0');
  const e = findAll(build('x*', {}), 'ab');
  assert.equal(e.length, 3); // before a, before b, at the end
  assert.equal(mark('ab', e), '⟦⟧a⟦⟧b⟦⟧');
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => spec.compute({ pattern: '(abc', text: 'abc' }), /not a valid regular expression/);
  assert.throws(() => spec.compute({ pattern: '', text: 'abc' }), /Type a regular expression/);
  assert.throws(() => spec.compute({ pattern: 'a', text: 'a'.repeat(200001) }), /too long/);
});
