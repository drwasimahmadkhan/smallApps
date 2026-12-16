const test = require('node:test');
const assert = require('node:assert/strict');
const { parse, spec } = require('./logic.js');
test('decodes and repeats', () => { const r = parse('https://a.com/p?q=winter+jacket&x=%26&x=2&flag'); assert.deepEqual(r.params, [['q', 'winter jacket'], ['x', '&'], ['x', '2'], ['flag', '']]); });
test('bare query', () => { assert.deepEqual(parse('?a=1&b=2').params, [['a', '1'], ['b', '2']]); assert.deepEqual(parse('a=1').params, [['a', '1']]); });
test('clean link drops trackers', () => { const r = spec.compute({ url: 'https://a.com/x?id=5&utm_source=n&fbclid=1#top' }); assert.equal(r.text, 'https://a.com/x?id=5#top'); });
test('bad percent stays as-is', () => { assert.deepEqual(parse('a=%E0%A4%A').params, [['a', '%E0%A4%A']]); });
test('empty', () => assert.throws(() => parse('  ')));
