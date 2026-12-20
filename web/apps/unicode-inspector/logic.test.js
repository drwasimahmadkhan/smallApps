const test = require('node:test');
const assert = require('node:assert/strict');
const { inspect, charName, graphemes, jsEscape, spec } = require('./logic.js');
const form = { text: '', show: 'all', norm: 'none' };

// Names checked against the Unicode Character Database (UnicodeData.txt, Unicode 15.1).
test('official names, including Urdu letters, currency, emoji and controls', () => {
  assert.equal(charName(0xE9), 'LATIN SMALL LETTER E WITH ACUTE');
  assert.equal(charName(0x20A8), 'RUPEE SIGN');
  assert.equal(charName(0x6D2), 'ARABIC LETTER YEH BARREE');
  assert.equal(charName(0x6BE), 'ARABIC LETTER HEH DOACHASHMEE');
  assert.equal(charName(0x1F600), 'GRINNING FACE');
  assert.equal(charName(0x200B), 'ZERO WIDTH SPACE');
  assert.equal(charName(0x0A), 'LINE FEED');
  assert.equal(charName(0xE000), '<private use>');
});
test('algorithmic names for CJK ideographs and Hangul syllables', () => {
  assert.equal(charName(0x4E2D), 'CJK UNIFIED IDEOGRAPH-4E2D');
  assert.equal(charName(0xAC00), 'HANGUL SYLLABLE GA');
  assert.equal(charName(0xD55C), 'HANGUL SYLLABLE HAN'); // 0xD55C - 0xAC00 = 10588 = 18*588 + 0*28 + 4 -> H + A + N
});
test('encodings worked out by hand', () => {
  const [e] = inspect('é');
  assert.deepEqual(e.utf8, [0xC3, 0xA9]);                     // 0xE9 = 00011 101001 -> 110 00011, 10 101001
  const [r] = inspect('₨');
  assert.deepEqual(r.utf8, [0xE2, 0x82, 0xA8]);              // 0x20A8 = 0010 000010 101000
  const [g] = inspect('😀');
  assert.deepEqual(g.utf8, [0xF0, 0x9F, 0x98, 0x80]);
  assert.deepEqual(g.utf16, [0xD83D, 0xDE00]);
  assert.equal(jsEscape('é\n😀"'), '"\\u00E9\\n\\u{1F600}\\""');
});
test('defaults: counts and the hidden zero-width space', () => {
  const d = {}; spec.inputs.forEach(i => { d[i.id] = i.value; });
  const r = spec.compute(d);
  // "Café ₨500 <ZWSP>😀 پاکستان": 20 code points, emoji takes 2 UTF-16 units,
  // UTF-8: 3 + 2 + 1 + 3 + 3 + 1 + 3 + 4 + 1 + 7×2 = 35 bytes
  assert.deepEqual(r.items.slice(0, 5).map(i => i.value), ['20', '20', '21', '35', '1 (U+200B)']);
  const odd = spec.compute({ ...d, show: 'odd' }).table.rows;
  assert.equal(odd.length, 1);
  assert.equal(odd[0][3], 'ZERO WIDTH SPACE');
});
test('grapheme count, bidi warning and normalisation', () => {
  assert.equal(graphemes('👨\u200D👩\u200D👧'), 1);                    // one family emoji made of 5 code points
  assert.equal(inspect('\u202E')[0].warn.startsWith('bidi control'), true);
  const r = spec.compute({ ...form, text: 'e\u0301' });          // e + combining acute
  assert.equal(r.items[5].value, 'not NFC: the same letters can be stored another way');
  const n = spec.compute({ ...form, text: 'e\u0301', norm: 'NFC' });
  assert.equal(n.table.rows.length, 1);
  assert.equal(n.table.rows[0][3], 'LATIN SMALL LETTER E WITH ACUTE');
});
test('refuses empty or oversized input and bad choices', () => {
  assert.throws(() => spec.compute(form), /Paste some text/);
  assert.throws(() => spec.compute({ ...form, text: 'x'.repeat(200001) }), /at most 200,000/);
  assert.throws(() => spec.compute({ ...form, text: 'x', show: 'some' }), /Choose which characters/);
  assert.throws(() => spec.compute({ ...form, text: 'x', norm: 'NFX' }), /normalisation/);
});
