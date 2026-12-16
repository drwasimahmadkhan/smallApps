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
