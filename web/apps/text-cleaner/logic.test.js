const test = require('node:test');
const assert = require('node:assert/strict');
const { clean } = require('./logic.js');
const ALL = { spaces: true, invisible: true, nbsp: true, joinLines: true, blankLines: true, quotes: true, dashes: true };
test('everything', () => { const r = clean('  a  b​\nc d “e” — f\n\n\n\ng  ', ALL); assert.equal(r.text, 'a b c d "e" - f\n\ng\n'); assert.equal(r.stats['Invisible characters removed'], 1); });
test('keeps lines unless asked', () => { assert.equal(clean('a\nb', { spaces: true }).text, 'a\nb\n'); });
test('windows line endings', () => { assert.equal(clean('a\r\n\r\n\r\n\r\nb', { blankLines: true }).text, 'a\n\nb\n'); });
test('empty stays empty', () => { assert.equal(clean('   ', ALL).text, ''); });
test('low quotes and stats through compute; empty input refused', () => {
  const { spec } = require('./logic.js');
  const r = spec.compute({ text: '„Hallo‚ x y', quotes: true, nbsp: true });
  assert.equal(r.text, `"Hallo' x y\n`);
  assert.equal(r.items.find(i => i.label === 'Quotes straightened').value, '2');
  assert.throws(() => spec.compute({ text: '   ' }), /Paste some text/);
});
test('keeps joiners that Urdu words and emoji need, removes stray ones', () => {
  const urdu = 'می\u200Cخواہم';                 // zero-width non-joiner inside a word
  const family = '\u{1F468}\u200D\u{1F469}\u200D\u{1F467}'; // man + woman + girl joined
  const r = clean(`${urdu} ${family} co\u200Cde`, { invisible: true });
  assert.equal(r.text, `${urdu} ${family} code\n`);
  assert.equal(r.stats['Invisible characters removed'], 1);
  assert.equal(clean('a\u00ADb\uFEFF', { invisible: true }).text, 'ab\n'); // soft hyphen and byte-order mark
});
test('reports every change, even with all options off', () => {
  const r = clean('  a\r\nb  ', {});
  assert.equal(r.text, 'a\nb\n');
  assert.equal(r.stats['Windows line breaks made plain'], 1);
  assert.equal(r.stats['Blank space trimmed from start and end'], 1);
  assert.deepEqual(clean('a\nb\n', {}).stats, {});
  const { spec } = require('./logic.js');
  assert.throws(() => spec.compute({ text: 'x'.repeat(5000001) }), /too long/);
});
