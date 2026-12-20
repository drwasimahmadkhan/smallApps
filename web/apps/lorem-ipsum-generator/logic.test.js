const test = require('node:test');
const assert = require('node:assert/strict');
const { generate, spec } = require('./logic.js');
test('exact word count and classic start', () => { const w = generate('words', 7, 1, true)[0].split(' '); assert.equal(w.length, 7); assert.equal(w.slice(0, 5).join(' '), 'Lorem ipsum dolor sit amet'); });
test('paragraph count and determinism', () => { const a = generate('paragraphs', 3, 5, true); assert.equal(a.length, 3); assert.ok(a[0].startsWith('Lorem ipsum dolor sit amet, consectetur adipiscing elit. ')); assert.deepEqual(a, generate('paragraphs', 3, 5, true)); });
test('sentences end with a period', () => { const s = generate('sentences', 4, 2, false)[0]; assert.equal((s.match(/\./g) || []).length, 4); });
test('html and limits', () => { assert.ok(spec.compute({ kind: 'paragraphs', count: '2', classic: true, html: true, seed: '1' }).text.startsWith('<p>Lorem')); assert.throws(() => spec.compute({ kind: 'paragraphs', count: '500', seed: '1' }), /at most 100/); });
test('one word classic', () => { assert.equal(generate('words', 1, 1, true)[0], 'Lorem'); });
test('compute counts words and sentences, rejects bad kinds', () => {
  const r = spec.compute({ kind: 'sentences', count: '5', classic: false, html: false, seed: '3' });
  assert.equal(r.items[1].value, '5');
  assert.equal(spec.compute({ kind: 'words', count: '12', classic: true, html: false, seed: '1' }).items[0].value, '12');
  assert.throws(() => spec.compute({ kind: 'lines', count: '2', seed: '1' }), /paragraphs, sentences or words/);
  assert.throws(() => spec.compute({ kind: 'words', count: '0', seed: '1' }), /at least 1/);
});
test('never the same word twice in a row, across many seeds', () => {
  for (let seed = 0; seed < 50; seed++) {
    const w = generate('words', 200, seed, seed % 2 === 0)[0].toLowerCase().split(' ');
    assert.equal(w.length, 200);
    for (let i = 1; i < w.length; i++) assert.notEqual(w[i], w[i - 1], `seed ${seed} word ${i}`);
  }
});
test('8 classic words then random ones; counts shown match the text', () => {
  const w = generate('words', 10, 4, true)[0].split(' ');
  assert.deepEqual(w.slice(0, 8), ['Lorem', 'ipsum', 'dolor', 'sit', 'amet', 'consectetur', 'adipiscing', 'elit']);
  const r = spec.compute({ kind: 'paragraphs', count: '2', classic: true, html: false, seed: '' }); // blank seed = 1
  assert.equal(r.text, spec.compute({ kind: 'paragraphs', count: '2', classic: true, html: false, seed: '1' }).text);
  assert.equal(r.items[0].value, String(r.text.split(/\s+/).length));
  assert.equal(r.items[1].value, String(r.text.match(/\./g).length));
  assert.equal(r.text.split('\n\n').length, 2);
});
test('refuses hex, exponent and blank counts', () => {
  assert.throws(() => spec.compute({ kind: 'words', count: '0x10', seed: '1' }), /valid number/);
  assert.throws(() => spec.compute({ kind: 'words', count: '1e2', seed: '1' }), /valid number/);
  assert.throws(() => spec.compute({ kind: 'words', count: '5', seed: '0b11' }), /valid number/);
  assert.throws(() => spec.compute({ kind: 'words', count: '', seed: '1' }), /how many/);
  assert.throws(() => spec.compute({ kind: 'paragraphs', count: '101', seed: '1' }), /at most 100/);
});
