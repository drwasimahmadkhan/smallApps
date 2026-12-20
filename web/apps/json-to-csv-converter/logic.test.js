const test = require('node:test');
const assert = require('node:assert/strict');
const { convert, spec, toDelimited } = require('./logic.js');

test('columns from all rows, nested flattened', () => {
  const t = convert('[{"a":1,"b":{"c":2}},{"a":3,"d":null,"e":"x"}]');
  assert.deepEqual(t.columns, ['a', 'b.c', 'd', 'e']); assert.deepEqual(t.rows, [[1, 2, '', ''], [3, '', '', 'x']]);
});
test('arrays joined or JSON', () => { assert.equal(convert('[{"t":["a","b"]}]', { arrays: 'join' }).rows[0][0], 'a; b'); assert.equal(convert('[{"t":["a"]}]', { arrays: 'json' }).rows[0][0], '["a"]'); });
test('object wrapping an array, and plain values', () => {
  assert.equal(convert('{"data":[{"x":1},{"x":2}]}').rows.length, 2);
  assert.deepEqual(convert('[1,"two"]'), { columns: ['value'], rows: [[1], ['two']] });
});
test('defaults: 2 rows, 5 columns in first-seen order', () => {
  const r = spec.compute({ json: '[{"name":"Ali","city":"Lahore","address":{"zip":"54000"},"tags":["a","b"]},{"name":"Sara","city":"Karachi","phone":"0300"}]', arrays: 'join', delimiter: ',' });
  assert.deepEqual(r.table.columns, ['name', 'city', 'address.zip', 'tags', 'phone']);
  assert.equal(r.text, '﻿name,city,address.zip,tags,phone\nAli,Lahore,54000,a; b,\nSara,Karachi,,,0300');
});
test('csv has BOM and quotes commas, quotes and newlines', () => {
  const r = spec.compute({ json: '[{"n":"a,b","q":"say \\"hi\\""}]', arrays: 'join', delimiter: ',' });
  assert.ok(r.text.startsWith('﻿n'));
  assert.match(r.text, /"a,b","say ""hi"""/);
});
test('semicolon and tab separators quote only what they must', () => {
  assert.equal(toDelimited(['a', 'b'], [['x;y', 'p,q']], ';'), 'a;b\n"x;y";p,q');
  assert.equal(spec.compute({ json: '[{"a":1,"b":2}]', arrays: 'join', delimiter: 'tab' }).text, '﻿a\tb\n1\t2');
});
test('bad JSON, empty array and empty input', () => {
  assert.throws(() => convert('{bad'), /not valid JSON/);
  assert.throws(() => convert('[]'), /empty/);
  assert.throws(() => convert('   '), /Paste some JSON/);
});

test('formula-like cells are prefixed in CSV output', () => {
  const r = spec.compute({ json: '[{"a":"=1+1","b":"+2","c":"-3","d":"@cmd"}]', arrays: 'join', delimiter: ',' });
  assert.equal(r.text, '\ufeffa,b,c,d\n\'=1+1,\'+2,\'-3,\'@cmd');
  assert.equal(toDelimited(['h'], [['=x;y']], ';'), 'h\n"\'=x;y"');
  assert.equal(toDelimited(['h'], [['plain']], ','), 'h\nplain');
});
