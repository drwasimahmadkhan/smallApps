const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../../shared/lib.js');
const { spec, generate, bits, WORDS } = require('./logic.js');
const set = new Set(WORDS);

test('the word list has exactly 1,024 different short lower-case words, so each word is 10 bits', () => {
  assert.equal(WORDS.length, 1024);
  assert.equal(set.size, 1024);
  assert.ok(WORDS.every(w => /^[a-z]{3,7}$/.test(w)));
  assert.equal(bits(6, false), 60);                                    // 6 x log2(1024)
  assert.equal(Math.round(bits(4, true) * 100) / 100, 45.32);           // 40 + log2(10 x 4 places)
});

test('six words joined by hyphens, every word from the list; same seed gives the same phrase', () => {
  const r = spec.compute({ words: '6', count: '5', sep: '-', capitals: false, digit: false }, 7);
  const lines = r.text.split('\n');
  assert.equal(lines.length, 5);
  for (const p of lines) { const w = p.split('-'); assert.equal(w.length, 6); assert.ok(w.every(x => set.has(x)), p); }
  assert.equal(r.items[0].value, lines[0]);
  assert.equal(r.items[1].value, 'Strong: 60.0 bits');
  // 2^59 guesses / 1e10 a second = 5.8e7 seconds = about 1.8 years
  assert.equal(r.items[2].value, '2 years');
  assert.equal(spec.compute({ words: '6', count: '1', sep: '-' }, 7).text, lines[0]);
});

test('capitals, camel case, spaces and a digit', () => {
  const rand = L.rng(3);
  const camel = generate(4, { sep: 'camel' }, rand);
  assert.match(camel, /^([A-Z][a-z]{2,6}){4}$/);
  const spaced = generate(3, { sep: ' ', capitals: true, digit: true }, rand);
  assert.equal(spaced.split(' ').length, 3);
  assert.equal((spaced.match(/\d/g) || []).length, 1);
  assert.ok(spaced.split(' ').every(w => set.has(w.replace(/\d/, '').toLowerCase())));
});

test('picks are spread evenly over the whole list (102,400 picks, about 100 each)', () => {
  const rand = L.rng(12345), seen = new Map();
  for (let i = 0; i < 25600; i++) for (const w of generate(4, { sep: ' ' }, rand).split(' ')) seen.set(w, (seen.get(w) || 0) + 1);
  assert.equal(seen.size, 1024);
  const counts = [...seen.values()];
  assert.ok(Math.min(...counts) > 55 && Math.max(...counts) < 150, `${Math.min(...counts)} to ${Math.max(...counts)}`);
});

test('refuses too few or too many words and bad settings with a clear message', () => {
  assert.throws(() => spec.compute({ words: '2', count: '1', sep: '-' }), /at least 3/);
  assert.throws(() => spec.compute({ words: '13', count: '1', sep: '-' }), /at most 12/);
  assert.throws(() => spec.compute({ words: 'six', count: '1', sep: '-' }), /valid number/);
  assert.throws(() => spec.compute({ words: '6', count: '0', sep: '-' }), /at least 1/);
  assert.throws(() => spec.compute({ words: '6', count: '1', sep: 'toString' }), /Choose a valid separator/);
});
