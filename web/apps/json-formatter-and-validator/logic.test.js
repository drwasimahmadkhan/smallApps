const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');

test('pretty prints with 2 spaces, 4 spaces and tabs', () => {
  assert.equal(app.format('{"a":1}', '2'), '{\n  "a": 1\n}');
  assert.equal(app.format('[1]', '4'), '[\n    1\n]');
  assert.equal(app.format('{"a":1}', 'tab'), '{\n\t"a": 1\n}');
});
test('minifies', () => { assert.equal(app.format('{ "a" : [1, 2] }', 'min'), '{"a":[1,2]}'); });
test('sorts keys deeply', () => { assert.equal(app.format('{"b":{"d":1,"c":2},"a":0}', 'min', true), '{"a":0,"b":{"c":2,"d":1}}'); });
test('summary counts values and depth of the defaults', () => {
  const r = app.spec.compute({ json: '{"name":"smallApps","apps":[1,2,3],"ok":true}', indent: '2', sort: false });
  assert.deepEqual(r.items.map(i => i.value), ['Valid JSON', 'object with 3 keys', '7', '2']);
});
test('warns only about numbers that really change, not about quoted ones', () => {
  assert.deepEqual(app.bigNumbers('{"id":12345678901234567890}'), { literal: '12345678901234567890', becomes: '12345678901234567000' });
  assert.equal(app.bigNumbers('{"id":"12345678901234567890","n":123456789012345}'), null);
  assert.equal(app.bigNumbers('[1234567890123456, 1.50, 2e3, -0.000125, 0]'), null); // 16 digits but below 2^53: exact
  assert.deepEqual(app.bigNumbers('[1e400]'), { literal: '1e400', becomes: 'null' });
  assert.deepEqual(app.bigNumbers('{"a\\"1":9007199254740993}'), { literal: '9007199254740993', becomes: '9007199254740992' });
  assert.match(app.spec.compute({ json: '[9007199254740993]', indent: 'min', sort: false }).note, /becomes 9007199254740992/);
});
test('warns when a key repeats in one object (JSON.parse keeps only the last)', () => {
  assert.equal(app.duplicateKey('{"a":1,"b":{"a":2},"c":[{"a":3},{"a":4}]}'), null);
  assert.equal(app.duplicateKey('{"a":1,"b":"a","a":2}'), 'a');
  assert.equal(app.duplicateKey('[{"x":{"k\\u0041":1,"kA":2}}]'), 'kA');
  const r = app.spec.compute({ json: '{"name":"Ali","name":"Sara"}', indent: 'min', sort: false });
  assert.equal(r.text, '{"name":"Sara"}');
  assert.match(r.note, /key "name" appears twice/);
});
test('reports line and column of an error', () => { assert.throws(() => app.format('{\n  "a": 1,\n}', '2'), /line 3, column 1/); });
test('empty input and bad options', () => {
  assert.throws(() => app.format('  ', '2'), /Paste some JSON/);
  assert.throws(() => app.spec.compute({ json: '{}', indent: '7', sort: false }), /output style/);
});
