const test = require('node:test');
const assert = require('node:assert/strict');
const { tokens, ngrams, countPhrase, spec } = require('./logic.js');
test('tokens keep apostrophes and other scripts', () => { assert.deepEqual(tokens("Don't stop, پاکستان 2024!"), ["don't", 'stop', 'پاکستان', '2024']); });
test('bigrams skip filler edges', () => { const t = tokens('the solar panels and the solar panels'); assert.deepEqual(ngrams(t, 2, true)[0], ['solar panels', 2]); });
test('phrase count', () => { assert.equal(countPhrase(tokens('Solar panels. solar Panels!'), 'solar panels'), 2); });
test('density note', () => { const r = spec.compute({ text: 'solar solar solar solar word', keyword: 'solar', size: '1', stop: true }); assert.match(r.note, /stuffing/); assert.match(r.items[0].value, /4 times · 80/); });
test('defaults by hand: 24 words, "solar panels" 3 times = 6/24 = 25%', () => {
  const r = spec.compute({ text: 'Solar panels cut electricity bills. Good solar panels last 25 years, and solar panels need little care. Net metering lets you sell extra power.', keyword: 'solar panels', size: '1', stop: true });
  assert.equal(r.items[0].value, '3 times · 25.0%');
  assert.equal(r.items[1].value, '24');
  assert.deepEqual(r.table.rows[0], ['panels', 3, '12.5%']);
  assert.throws(() => spec.compute({ text: 'one two three four five', keyword: '', size: '4', stop: true }), /phrases/);
});
test('re-audit: vowel signs and diacritics stay inside words (Hindi, Urdu with aerab)', () => {
  assert.deepEqual(tokens('हिन्दी भाषा मُلک'), ['हिन्दी', 'भाषा', 'मُلک']);
  const r = spec.compute({ text: 'हिन्दी भाषा हिन्दी शब्द हिन्दी गीत', keyword: 'हिन्दी', size: '1', stop: true });
  assert.equal(r.items[0].value, '3 times · 50.0%'); // 3 of 6 words
  assert.deepEqual(r.table.rows[0], ['हिन्दी', 3, '50.0%']);
});
