const test = require('node:test');
const assert = require('node:assert/strict');
const { generate, spec } = require('./logic.js');
test('exact word count and classic start', () => { const w = generate('words', 7, 1, true)[0].split(' '); assert.equal(w.length, 7); assert.equal(w.slice(0, 5).join(' '), 'Lorem ipsum dolor sit amet'); });
test('paragraph count and determinism', () => { const a = generate('paragraphs', 3, 5, true); assert.equal(a.length, 3); assert.ok(a[0].startsWith('Lorem ipsum dolor sit amet, consectetur adipiscing elit. ')); assert.deepEqual(a, generate('paragraphs', 3, 5, true)); });
test('sentences end with a period', () => { const s = generate('sentences', 4, 2, false)[0]; assert.equal((s.match(/\./g) || []).length, 4); });
test('html and limits', () => { assert.ok(spec.compute({ kind: 'paragraphs', count: '2', classic: true, html: true, seed: '1' }).text.startsWith('<p>Lorem')); assert.throws(() => spec.compute({ kind: 'paragraphs', count: '500', seed: '1' })); });
test('one word classic', () => { assert.equal(generate('words', 1, 1, true)[0], 'Lorem'); });
