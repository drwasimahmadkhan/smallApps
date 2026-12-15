const test = require('node:test');
const assert = require('node:assert/strict');
const { convert, spec } = require('./logic.js');
test('columns from all rows, nested flattened', () => {
  const t = convert('[{"a":1,"b":{"c":2}},{"a":3,"d":null,"e":"x"}]');
  assert.deepEqual(t.columns, ['a', 'b.c', 'd', 'e']); assert.deepEqual(t.rows, [[1, 2, '', ''], [3, '', '', 'x']]);
});
test('arrays joined or JSON', () => { assert.equal(convert('[{"t":["a","b"]}]', { arrays: 'join' }).rows[0][0], 'a; b'); assert.equal(convert('[{"t":["a"]}]', { arrays: 'json' }).rows[0][0], '["a"]'); });
test('object wrapping an array', () => { assert.equal(convert('{"data":[{"x":1},{"x":2}]}').rows.length, 2); });
test('bad JSON', () => { assert.throws(() => convert('{bad'), /not valid JSON/); assert.throws(() => convert('[]'), /empty/); });
test('csv has BOM and quotes', () => { const r = spec.compute({ json: '[{"n":"a,b"}]', arrays: 'join' }); assert.ok(r.text.startsWith('﻿n')); assert.match(r.text, /"a,b"/); });
