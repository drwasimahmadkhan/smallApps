const test = require('node:test');
const assert = require('node:assert/strict');
const { parseRules, build, decide, patternMatches, spec } = require('./logic.js');
const rows = [{ agent: '*', type: 'Disallow', path: '/admin/' }, { agent: '*', type: 'Allow', path: '/admin/public/' }, { agent: '*', type: 'Disallow', path: '/*.pdf$' }, { agent: 'GPTBot', type: 'Disallow', path: '/' }];

test('builds grouped robots.txt with sitemap', () => {
  const t = build(parseRules(rows), ['https://www.example.com/sitemap.xml'], '').text;
  assert.equal(t, 'User-agent: *\nDisallow: /admin/\nAllow: /admin/public/\nDisallow: /*.pdf$\n\nUser-agent: GPTBot\nDisallow: /\n\nSitemap: https://www.example.com/sitemap.xml\n');
  assert.equal(build([], [], '').text, 'User-agent: *\nDisallow:\n');
  assert.match(build(parseRules(rows.slice(0, 1)), [], '10').text, /^User-agent: \*\nCrawl-delay: 10\nDisallow: \/admin\/\n$/);
});
test('longest match wins, Allow wins a tie (RFC 9309 / Google)', () => {
  const r = parseRules(rows);
  assert.equal(decide(r, 'Googlebot', '/admin/public/prices').allowed, true);   // Allow (14 chars) beats Disallow /admin/ (7)
  assert.equal(decide(r, 'Googlebot', '/admin/users').allowed, false);
  const tie = parseRules([{ agent: '*', type: 'Disallow', path: '/page' }, { agent: '*', type: 'Allow', path: '/page' }]);
  assert.equal(decide(tie, 'Bingbot', '/page').allowed, true);
});
test('wildcards and $ anchor', () => {
  assert.equal(patternMatches('/*.pdf$', '/files/report.pdf'), true);
  assert.equal(patternMatches('/*.pdf$', '/files/report.pdf?x=1'), false);
  assert.equal(patternMatches('/fish*', '/fishheads/x'), true);
  assert.equal(patternMatches('/fish', '/Fish'), false); // paths are case-sensitive
  const r = parseRules(rows);
  assert.equal(decide(r, 'Googlebot', 'https://www.example.com/files/a.pdf').allowed, false);
});
test('a crawler with its own group ignores the * group', () => {
  const r = parseRules(rows);
  assert.equal(decide(r, 'GPTBot/1.0', '/blog').allowed, false);
  assert.equal(decide(r, 'GPTBot', '/robots.txt').allowed, true);
  assert.equal(decide(r, 'Googlebot', '/blog').why, 'no rule matches this path');
});
test('defaults show the test verdict', () => {
  const d = {}; spec.inputs.forEach(i => { d[i.id] = i.value; });
  const r = spec.compute(d);
  assert.equal(r.items[0].value, 'Allowed (Allow: /admin/public/)');
  assert.equal(r.items[1].value, '2');
});
test('refuses bad rules and addresses with friendly messages', () => {
  assert.throws(() => parseRules([{ agent: '*', type: 'Disallow', path: 'admin' }]), /must start with \//);
  assert.throws(() => parseRules([{ agent: 'Google bot', type: 'Disallow', path: '/' }]), /crawler name/);
  assert.throws(() => parseRules([{ agent: '*', type: 'Allow', path: '' }]), /needs a path/);
  const d = { rules: rows, sitemaps: 'sitemap.xml', delay: '', testPath: '', testAgent: '' };
  assert.throws(() => spec.compute(d), /full sitemap address/);
  assert.throws(() => spec.compute({ ...d, sitemaps: '', delay: 'soon' }), /valid number/);
  assert.throws(() => spec.compute({ ...d, sitemaps: '', testPath: 'admin' }), /must start with \//);
});
test('non-English path characters are percent-encoded', () => {
  assert.equal(parseRules([{ agent: '*', type: 'Disallow', path: '/خبریں/' }])[0].path, '/%D8%AE%D8%A8%D8%B1%DB%8C%DA%BA/');
});
test('Googlebot-Image follows the Googlebot group when it has none of its own', () => {
  const r = parseRules([{ agent: 'Googlebot', type: 'Disallow', path: '/private/' }, { agent: '*', type: 'Disallow', path: '/' }]);
  assert.equal(decide(r, 'Googlebot-Image', '/photos/a.jpg').allowed, true);
  assert.equal(decide(r, 'Googlebot-Image', '/private/a.jpg').allowed, false);
  assert.equal(decide(r, 'Bingbot', '/photos/a.jpg').allowed, false);
  assert.throws(() => spec.compute({ rules: [], sitemaps: '', delay: '0x5', testPath: '', testAgent: '' }), /valid number/);
});
