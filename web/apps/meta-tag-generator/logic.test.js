const test = require('node:test');
const assert = require('node:assert/strict');
const { buildTags, toHtml, lengthVerdict, spec } = require('./logic.js');
const form = { title: 'Home', description: '', url: '', image: '', siteName: '', type: 'website', twitter: '', locale: '', robots: 'index, follow' };

test('minimal page: title, og type/title and a summary card', () => {
  assert.equal(toHtml(buildTags(form).tags), '<title>Home</title>\n<meta property="og:type" content="website">\n<meta property="og:title" content="Home">\n<meta name="twitter:card" content="summary">\n');
});
test('values are escaped and whitespace collapsed', () => {
  const html = toHtml(buildTags({ ...form, title: 'Tom & "Jerry" <3', description: 'line one\n  line two' }).tags);
  assert.match(html, /<title>Tom &amp; &quot;Jerry&quot; &lt;3<\/title>/);
  assert.match(html, /<meta name="description" content="line one line two">/);
});
test('full set: canonical, image gives a large card, handle, locale, noindex', () => {
  const b = buildTags({ ...form, url: 'https://ex.com/a', image: 'https://ex.com/i.png', twitter: '@smallapps', locale: 'ur_PK', robots: 'noindex, follow', siteName: 'Ex' });
  const keys = b.tags.map(t => t[1]);
  assert.deepEqual(keys, ['', 'robots', 'canonical', 'og:type', 'og:title', 'og:url', 'og:image', 'og:site_name', 'og:locale', 'twitter:card', 'twitter:site']);
  assert.equal(b.tags[9][2], 'summary_large_image');
  assert.equal(b.tags[10][2], '@smallapps');
});
test('length advice: 60-character title is fine, 61 is long', () => {
  assert.equal(lengthVerdict(60, 30, 60, 'title'), '60 characters (good)');
  assert.match(lengthVerdict(61, 30, 60, 'title'), /may cut it after about 60/);
  const d = {}; spec.inputs.forEach(i => { d[i.id] = i.value; });
  const r = spec.compute(d);
  // "Zakat Calculator 2026: Gold, Silver & Cash | Example Finance" = 60 characters
  assert.equal(r.items[0].value, '60 characters (good)');
  // title, description, canonical, og:type, og:title, og:description, og:url, og:image, og:site_name, twitter:card
  assert.equal(r.items[3].value, '10');
});
test('refuses bad input with friendly messages', () => {
  assert.throws(() => buildTags({ ...form, title: '  ' }), /page title/);
  assert.throws(() => buildTags({ ...form, image: '/img/share.png' }), /full address/);
  assert.throws(() => buildTags({ ...form, twitter: '@this_handle_is_too_long' }), /1 to 15/);
  assert.throws(() => buildTags({ ...form, locale: 'english' }), /language_COUNTRY/);
  assert.throws(() => buildTags({ ...form, url: 'javascript:alert(1)' }), /https:\/\//);
});
