const test = require('node:test');
const assert = require('node:assert/strict');
const { parseList, toXml, xmlEscape, spec } = require('./logic.js');
const form = { urls: '', base: '', lastmod: '', changefreq: '', priority: '' };

test('escapes the five XML special characters', () => {
  assert.equal(xmlEscape(`a&b<c>d"e'f`), 'a&amp;b&lt;c&gt;d&quot;e&apos;f');
});
test('paths resolve against the base; duplicates and fragments dropped', () => {
  const r = parseList('https://www.example.com/\n/about 2026-11-02\n/about#team\n# a comment', 'https://www.example.com');
  assert.deepEqual(r.entries, [{ loc: 'https://www.example.com/', lastmod: '' }, { loc: 'https://www.example.com/about', lastmod: '2026-11-02' }]);
  assert.equal(r.dupes, 1);
});
test('urdu path is percent-encoded as UTF-8 and & escaped in XML', () => {
  const r = parseList('/اردو?a=1&b=2', 'https://example.pk');
  assert.equal(r.entries[0].loc, 'https://example.pk/%D8%A7%D8%B1%D8%AF%D9%88?a=1&b=2');
  const xml = toXml(r.entries, { lastmod: '2026-12-01', changefreq: 'weekly', priority: 1 });
  assert.equal(xml, '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n  <url>\n    <loc>https://example.pk/%D8%A7%D8%B1%D8%AF%D9%88?a=1&amp;b=2</loc>\n    <lastmod>2026-12-01</lastmod>\n    <changefreq>weekly</changefreq>\n    <priority>1.0</priority>\n  </url>\n</urlset>\n');
});
test('defaults: three unique URLs, one duplicate', () => {
  const d = {}; spec.inputs.forEach(i => { d[i.id] = i.value; });
  const r = spec.compute(d);
  assert.equal(r.items[0].value, '3');
  assert.equal(r.items[1].value, '1');
  assert.match(r.text, /<loc>https:\/\/www\.example\.com\/blog\/zakat-guide\?lang=ur&amp;ref=home<\/loc>/);
  assert.equal(spec.compute({ ...form, urls: 'https://a.com/x', priority: '0.85' }).text.includes('<priority>0.85</priority>'), true);
});
test('refuses wrong input with friendly messages', () => {
  assert.throws(() => spec.compute({ ...form, urls: '/about' }), /Fill in the base address/);
  assert.throws(() => spec.compute({ ...form, urls: 'https://a.com/\nhttps://b.com/' }), /different site/);
  assert.throws(() => spec.compute({ ...form, urls: 'https://a.com/ 2026-02-30' }), /not a real calendar date/);
  assert.throws(() => spec.compute({ ...form, urls: 'https://a.com/', priority: '1.5' }), /at most 1/);
  assert.throws(() => spec.compute({ ...form, urls: 'ftp://a.com/x' }), /http:\/\/ and https:\/\//);
  assert.throws(() => spec.compute({ ...form, urls: '   ' }), /at least one URL/);
  assert.throws(() => spec.compute({ ...form, urls: 'www.example.com/page' }), /full URL/);
});
test('hex-looking priority is refused, not read as 1', () => {
  assert.throws(() => spec.compute({ ...form, urls: 'https://a.com/', priority: '0x1' }), /valid number/);
});
