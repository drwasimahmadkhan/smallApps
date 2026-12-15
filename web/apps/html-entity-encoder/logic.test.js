const test = require('node:test');
const assert = require('node:assert/strict');
const { encode, decode } = require('./logic.js');
test('escape basics', () => { assert.equal(encode('<a href="x">Tom & Jerry\'s</a>'), '&lt;a href=&quot;x&quot;&gt;Tom &amp; Jerry&#39;s&lt;/a&gt;'); });
test('escape all non-ascii incl emoji', () => { assert.equal(encode('é😀', true), '&#233;&#128512;'); });
test('decode named numeric hex', () => { assert.equal(decode('&lt;b&gt; &amp;amp; &#233; &#x1F600; &copy; &unknown;'), '<b> &amp; é 😀 © &unknown;'); });
test('invalid code points left alone', () => { assert.equal(decode('&#xD800; &#0;'), '&#xD800; &#0;'); });
test('round trip', () => { const s = 'a<b>&"c\' ü'; assert.equal(decode(encode(s, true)), s); });
