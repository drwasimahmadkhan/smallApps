const test = require('node:test');
const assert = require('node:assert/strict');
const { replaceAll, parsePairs } = require('./logic.js');
test('plain text with special chars', () => { const r = replaceAll('a.b a.b', [['a.b', '$1']], {}); assert.equal(r.text, '$1 $1'); assert.equal(r.counts[0][2], 2); });
test('regex groups', () => { assert.equal(replaceAll('ORD-12 ORD-7', [['ORD-(\\d+)', '#$1']], { regex: true, matchCase: true }).text, '#12 #7'); });
test('whole words and case', () => { assert.equal(replaceAll('cat Cat category', [['cat', 'dog']], { whole: true }).text, 'dog dog category'); assert.equal(replaceAll('cat Cat', [['cat', 'dog']], { matchCase: true }).text, 'dog Cat'); });
test('unicode whole word', () => { assert.equal(replaceAll('کتاب کتابیں', [['کتاب', 'book']], { whole: true }).text, 'book کتابیں'); });
test('pairs parsing and errors', () => { assert.deepEqual(parsePairs('a => b\n\nx=>'), [['a', 'b'], ['x', '']]); assert.throws(() => parsePairs('nope'), /find => replace/); assert.throws(() => replaceAll('x', [['(', 'y']], { regex: true }), /not a valid/); });
