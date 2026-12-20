const test = require('node:test');
const assert = require('node:assert/strict');
const { encode, decode } = require('./logic.js');
test('escape basics', () => { assert.equal(encode('<a href="x">Tom & Jerry\'s</a>'), '&lt;a href=&quot;x&quot;&gt;Tom &amp; Jerry&#39;s&lt;/a&gt;'); });
test('escape all non-ascii incl emoji', () => { assert.equal(encode('é😀', true), '&#233;&#128512;'); });
test('decode named numeric hex', () => { assert.equal(decode('&lt;b&gt; &amp;amp; &#233; &#x1F600; &copy; &unknown;'), '<b> &amp; é 😀 © &unknown;'); });
test('invalid code points left alone', () => { assert.equal(decode('&#xD800; &#0;'), '&#xD800; &#0;'); });
test('round trip', () => { const s = 'a<b>&"c\' ü'; assert.equal(decode(encode(s, true)), s); });
test('compute counts entities and rejects bad modes', () => {
  const { spec } = require('./logic.js');
  const r = spec.compute({ text: '<p class="note">Fish & chips — 5 > 3</p>', mode: 'encode', all: false });
  assert.equal(r.text, '&lt;p class=&quot;note&quot;&gt;Fish &amp; chips — 5 &gt; 3&lt;/p&gt;');
  assert.equal(r.items[1].value, '8'); // &lt; x2, &gt; x3, &quot; x2, &amp; x1
  const d = spec.compute({ text: '&lt;&bogus;&#65;', mode: 'decode', all: false });
  assert.equal(d.text, '<&bogus;A'); assert.equal(d.items[1].value, '2'); assert.equal(d.items[2].value, '1');
  assert.throws(() => spec.compute({ text: 'x', mode: 'zip', all: false }), /escape or unescape/);
});
test('HTML4 named set and Windows-1252 numeric codes (WHATWG table)', () => {
  // &#150; is how old Word text wrote an en dash; browsers show U+2013, as do &#x80; (euro) and &#153; (trade mark).
  assert.equal(decode('&#150; &#x80; &#153; &#147;hi&#148;'), '– € ™ “hi”');
  assert.equal(decode('caf&eacute; &rsquo; &alpha;&beta; &hearts; &nbsp;|'), 'café ’ αβ ♥  |');
  // Names are case-sensitive and must not reach object built-ins.
  assert.equal(decode('&AMP; &toString; &constructor;'), '&AMP; &toString; &constructor;');
});
test('a lone surrogate is written as the replacement character', () => {
  assert.equal(encode('a\uD800b', true), 'a&#65533;b');
  assert.equal(encode('😀', true), '&#128512;'); // a proper pair stays one code point
});
