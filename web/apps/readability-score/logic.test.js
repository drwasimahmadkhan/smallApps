const test = require('node:test');
const assert = require('node:assert/strict');
const { syllables, analyse, sentences } = require('./logic.js');
test('syllables', () => { assert.equal(syllables('cat'), 1); assert.equal(syllables('happy'), 2); assert.equal(syllables('beautiful'), 3); assert.equal(syllables('organisation'), 5); assert.equal(syllables('make'), 1); });
test('sentences', () => { assert.equal(sentences('One. Two! Three? four').length, 3); assert.equal(sentences('Pi is 3.14 today. Yes.').length, 2); });
test('easy beats hard', () => { const e = analyse('The cat sat. The dog ran. We had fun.'); const h = analyse('Comprehensive organisational restructuring necessitates considerable deliberation.'); assert.ok(e.ease > 90 && h.ease < 10); });
test('too short', () => assert.throws(() => analyse('Hi'), /sentence/));
