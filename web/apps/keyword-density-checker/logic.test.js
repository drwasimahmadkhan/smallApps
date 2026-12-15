const test = require('node:test');
const assert = require('node:assert/strict');
const { tokens, ngrams, countPhrase, spec } = require('./logic.js');
test('tokens keep apostrophes and other scripts', () => { assert.deepEqual(tokens("Don't stop, پاکستان 2024!"), ["don't", 'stop', 'پاکستان', '2024']); });
test('bigrams skip filler edges', () => { const t = tokens('the solar panels and the solar panels'); assert.deepEqual(ngrams(t, 2, true)[0], ['solar panels', 2]); });
test('phrase count', () => { assert.equal(countPhrase(tokens('Solar panels. solar Panels!'), 'solar panels'), 2); });
test('density note', () => { const r = spec.compute({ text: 'solar solar solar solar word', keyword: 'solar', size: '1', stop: true }); assert.match(r.note, /stuffing/); assert.match(r.items[0].value, /4 times · 80/); });
