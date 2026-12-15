const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
test('pretty prints', () => { assert.equal(app.format('{"a":1}', '2'), '{\n  "a": 1\n}'); });
test('minifies', () => { assert.equal(app.format('{ "a" : [1, 2] }', 'min'), '{"a":[1,2]}'); });
test('sorts keys deeply', () => { assert.equal(app.format('{"b":{"d":1,"c":2},"a":0}', 'min', true), '{"a":0,"b":{"c":2,"d":1}}'); });
test('reports line and column', () => { assert.throws(() => app.format('{\n  "a": 1,\n}', '2'), /line 3/); });
test('empty input', () => { assert.throws(() => app.format('  ', '2'), /Paste some JSON/); });
