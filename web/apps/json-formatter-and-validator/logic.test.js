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
test('warns about numbers that lose digits, not about quoted ones', () => {
  assert.equal(app.bigNumbers('{"id":12345678901234567890}'), '12345678901234567890');
  assert.equal(app.bigNumbers('{"id":"12345678901234567890","n":123456789012345}'), '');
  assert.match(app.spec.compute({ json: '[9007199254740993]', indent: 'min', sort: false }).note, /more than 15 digits/);
});
test('reports line and column of an error', () => { assert.throws(() => app.format('{\n  "a": 1,\n}', '2'), /line 3, column 1/); });
test('empty input and bad options', () => {
  assert.throws(() => app.format('  ', '2'), /Paste some JSON/);
  assert.throws(() => app.spec.compute({ json: '{}', indent: '7', sort: false }), /output style/);
});
