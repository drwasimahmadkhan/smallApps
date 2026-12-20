const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const one = (link, expected) => app.spec.compute({ links: link, expected: expected || '', details: true });
const levels = r => r.signs.map(s => s.level).sort().join(',');

test('real site is the registrable domain: www.hbl.com -> hbl.com; meezanbank.com.pk keeps .com.pk; hbl.com.verify-account.xyz -> verify-account.xyz', () => {
  assert.equal(app.siteOf('www.hbl.com'), 'hbl.com');
  assert.equal(app.siteOf('online.meezanbank.com.pk'), 'meezanbank.com.pk');
  const r = one('https://www.hbl.com/personal');
  assert.deepEqual(r.items.map(i => i.value), ['No warning signs', 'hbl.com', '0']);
  const bad = app.check('http://hbl.com.verify-account.xyz/login', '');
  assert.equal(bad.site, 'verify-account.xyz');
  // not https (low), mentions HBL on another site (high), .xyz (medium), bait words login/verify/account (low)
  assert.equal(levels(bad), 'high,low,low,medium');
  assert.equal(app.verdict(bad.signs), 'Dangerous');
});

test('classic tricks are caught: user@ part, IP address, look-alike letters, Cyrillic a, app downloads, redirects', () => {
  assert.match(app.check('https://hbl.com@evil.example/', '').signs[0].text, /actually opens evil.example/);
  assert.match(app.check('http://192.168.0.1/login', '').signs.map(s => s.text).join(' '), /bare IP address/);
  assert.equal(app.check('https://paypa1.com/signin', '').signs[0].text, 'paypa1.com looks like paypal.com with letters swapped for look-alikes.');
  assert.equal(app.check('https://rnicrosoft.com', '').signs[0].text, 'rnicrosoft.com looks like microsoft.com with letters swapped for look-alikes.');
  const cyr = app.check('https://\u0430pple.com', '');
  assert.equal(cyr.site, 'xn--pple-43d.com');
  assert.equal(levels(cyr), 'high,high');
  assert.equal(app.verdict(app.check('https://example.com/JazzCash.apk', '').signs), 'Dangerous');
  assert.equal(app.check('https://www.google.com/url?q=x&url=https://evil.tk/a', '').signs[0].text, 'Passes you on to another site: evil.tk.');
  assert.equal(app.verdict(app.check('javascript:alert(1)', '').signs), 'Dangerous');
});

test('short links are suspicious, a missing https:// is not blamed, expected site is checked, several links are counted', () => {
  assert.deepEqual(one('https://bit.ly/3xYzAbc').items.map(i => i.value), ['Suspicious', 'bit.ly', '1']);
  assert.deepEqual(one('www.ubldigital.com').items.map(i => i.value), ['No warning signs', 'ubldigital.com', '0']);
  assert.equal(one('https://mystore.shop/products').items[0].value, 'Some caution'); // .shop alone is only a low sign
  const r = one('https://www.meezanbank.com.pk', 'https://www.meezanbank.com/');
  assert.deepEqual(r.table.rows[0].slice(1, 3), ['meezanbank.com.pk', 'Dangerous']);
  assert.match(r.table.rows[0][3], /Not the site you expected \(meezanbank\.com\)/);
  assert.equal(one('https://online.meezanbank.com/login', 'meezanbank.com').items[0].value, 'No warning signs');
  const many = app.spec.compute(app.spec.inputs.reduce((o, i) => (o[i.id] = i.value, o), {}));
  assert.deepEqual(many.items.map(i => [i.label, i.value]), [['Dangerous', '2 of 4 links'], ['Suspicious', '1 of 4 links'], ['No warning signs', '1 of 4 links'], ['Links checked', '4']]);
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => one(''), /at least one link/);
  assert.throws(() => one('http://exa mple.com'), /not a web address/);
  assert.throws(() => one('https://hbl.com', 'my bank'), /plain name like hbl.com/);
  assert.throws(() => one(Array.from({ length: 101 }, (_, i) => `site${i}.com`).join('\n')), /at most 100 links/);
});
