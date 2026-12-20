const test = require('node:test');
const assert = require('node:assert/strict');
const { acronym, words, spec } = require('./logic.js');

test('first letters of each word', () => {
  assert.equal(acronym('Pakistan International Airlines').acronym, 'PIA');
  assert.equal(acronym('Federal Board of Revenue').acronym, 'FBR');
  assert.equal(acronym('Federal Board of Revenue', { skipSmall: false }).acronym, 'FBOR');
});

test('hyphens split words; apostrophes keep a word whole', () => {
  assert.equal(acronym('state-of-the-art', { skipSmall: false }).acronym, 'SOTA');
  assert.equal(acronym('state-of-the-art').acronym, 'SA');
  assert.deepEqual(words("Women's Protection Authority"), ["Women's", 'Protection', 'Authority']);
});

test('styles and more letters per word', () => {
  assert.equal(acronym('Pakistan International Airlines', { style: 'dots' }).acronym, 'P.I.A.');
  assert.equal(acronym('Water and Power Development Authority', { letters: 2 }).acronym, 'WAPODEAU');
  assert.equal(acronym('Water and Power', { letters: 2, style: 'title' }).acronym, 'Wapo');
  assert.equal(acronym('the of and').acronym, 'TOA'); // only small words: use them all
  assert.equal(acronym('پاکستان ریلوے').acronym, 'پر'); // Urdu letters work too
});

test('form: several phrases give a table and a list', () => {
  const r = spec.compute({ phrases: 'Pakistan International Airlines\nFederal Board of Revenue\nState of the art', letters: '1', style: 'upper', skipSmall: true });
  assert.equal(r.text, 'PIA\nFBR\nSA');
  assert.deepEqual(r.table.rows[1], ['Federal Board of Revenue', 'FBR', 'Federal Board Revenue', 'of']);
  assert.equal(r.items[1].value, 'PIA'); // nothing to skip in the first phrase
  assert.equal(r.items[2].value, 'P.I.A.');
});

test('refuses empty phrases, symbols only and bad letter counts', () => {
  const base = { phrases: 'Federal Board', letters: '1', style: 'upper', skipSmall: true };
  assert.throws(() => spec.compute({ ...base, phrases: '  \n ' }), /Type a phrase/);
  assert.throws(() => spec.compute({ ...base, phrases: 'ok words\n!!! ???' }), /Line 2: .* no letters/);
  assert.throws(() => spec.compute({ ...base, letters: '0' }), /at least 1/);
  assert.throws(() => spec.compute({ ...base, letters: 'two' }), /valid number/);
  assert.throws(() => spec.compute({ ...base, letters: '1.5' }), /whole number/);
  assert.throws(() => spec.compute({ ...base, letters: '0x2' }), /valid number/);
});
