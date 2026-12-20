const test = require('node:test');
const assert = require('node:assert/strict');
const { stats, xLength, check, spec } = require('./logic.js');

test('X weighting by its published rules', () => {
  assert.equal(xLength('Hello'), 5);
  assert.equal(xLength('سلام'), 4);            // Arabic-script letters (U+0600 block) weigh 1
  assert.equal(xLength('日本'), 4);             // CJK weighs 2
  assert.equal(xLength('👍🏽'), 2);             // emoji with skin tone: one emoji
  assert.equal(xLength('👨‍👩‍👧'), 2);             // family joined with ZWJ: one emoji
  assert.equal(xLength('a — b'), 5);           // em dash U+2014 is in the 8208-8223 range
  assert.equal(xLength('€'), 2);               // U+20AC is outside the light ranges
  // "Read " 5 + link 23 + " now" 4
  assert.equal(xLength('Read https://example.com/a/very/long/path/that/is/long now'), 32);
  assert.equal(xLength('see example.pk.'), 4 + 23 + 1); // bare domain is a link; the full stop is not
});

test('characters as seen, UTF-16 units, hashtags and mentions', () => {
  const s = stats('👍🏽 #Pakistan #2026 @ali_k email@x.com');
  assert.equal(s.grapheme, 36);
  assert.equal(s.utf16, 39);                   // 35 plain + the emoji and its skin tone at 2 units each
  assert.equal(s.hashtags, 1);                 // #2026 has no letter, so it is not a hashtag
  assert.equal(s.mentions, 1);                 // the @ in an email address is not a mention
  assert.equal(stats('').lines, 0);
});

test('defaults: shop post, counted by hand', () => {
  const d = {}; spec.inputs.forEach(i => { d[i.id] = i.value; });
  const r = spec.compute(d);
  // line 1: 18 + emoji 2 + 41 = 61; newline 1; line 2: 27 + link 23; two newlines; line 3: 37 -> 151
  assert.equal(r.items[0].value, '151 / 280: 129 left');
  assert.equal(r.items[1].value, '154');
  assert.equal(r.items[4].value, '3');
  const ig = r.table.rows.find(x => x[0] === 'Instagram caption');
  assert.deepEqual(ig.slice(1, 5), ['2,200', '155', '2,045', 'yes']);
});

test('over the limit, Instagram hashtag cap and your own limit', () => {
  const over = check('a'.repeat(281), '').rows.find(r => r.id === 'x');
  assert.equal(over.left, -1);
  const tags = Array.from({ length: 31 }, (_, i) => '#tag' + i).join(' ');
  assert.match(spec.compute({ text: tags, platform: 'ig', limit: '' }).items[4].value, /31 \(Instagram allows 30\)/);
  const r = spec.compute({ text: 'Assalam o Alaikum', platform: 'custom', limit: '10' });
  assert.equal(r.items[0].value, '17 / 10: 7 over');
});

test('refuses bad limits with friendly messages', () => {
  assert.throws(() => check('x', 'ten'), /whole number/);
  assert.throws(() => check('x', '0x20'), /whole number/);
  assert.throws(() => check('x', '0'), /at least 1/);
  assert.throws(() => spec.compute({ text: 'x', platform: 'custom', limit: '' }), /Enter your own limit/);
  assert.throws(() => spec.compute({ text: 'x', platform: 'myspace', limit: '' }), /Choose a platform/);
});
