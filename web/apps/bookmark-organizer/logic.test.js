const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, exportHtml, readUrl, sameKey } = require('./logic.js');
const base = {};
for (const i of spec.inputs) base[i.id] = JSON.parse(JSON.stringify(i.value));
const run = o => spec.compute(Object.assign({}, base, o));
const item = (r, label) => (r.items.find(i => i.label === label) || {}).value;

test('example list: 4 links, tags counted by hand, "daraz.pk" read as https://daraz.pk/', () => {
  const r = run({});
  assert.equal(item(r, 'Bookmarks'), '4');
  assert.equal(item(r, 'Tags'), 'pakistan (2), dev (1), news (1), shopping (1), tax (1)');
  assert.equal(item(r, 'Saved twice'), 'none');
  assert.deepEqual(r.table.rows[3], ['Daraz', 'daraz.pk', 'shopping', 'https://daraz.pk/']);
  assert.deepEqual(r.table.rows[0].slice(0, 2), ['Dawn News', 'dawn.com']);
});

test('filter by tag (any case), search, and sort by site', () => {
  assert.equal(item(run({ tag: 'Pakistan' }), 'Bookmarks'), '2 shown of 4');
  assert.deepEqual(run({ search: 'gov' }).table.rows.map(x => x[0]), ['FBR IRIS (tax returns)']);
  assert.deepEqual(run({ sort: 'site' }).table.rows.map(x => x[1]), ['daraz.pk', 'dawn.com', 'developer.mozilla.org', 'iris.fbr.gov.pk']);
  assert.match(item(run({ tag: 'cricket' }), 'Tag filter'), /No link has the tag "cricket"/);
});

test('the same page saved twice is found despite www, http, a trailing slash or an #anchor', () => {
  const r = run({ bookmarks: base.bookmarks.concat([{ title: '', url: 'http://dawn.com#top', tags: '' }]) });
  assert.equal(item(r, 'Saved twice'), 'row 5 repeats row 1');
  assert.equal(r.table.rows[4][0], 'dawn.com'); // blank title falls back to the site
  assert.notEqual(sameKey(readUrl('dawn.com/news', 'x')), sameKey(readUrl('dawn.com/sport', 'x')));
});

test('export is a browser bookmarks file with one folder per first tag, text escaped', () => {
  const html = exportHtml([{ title: 'Tom & Jerry <3', url: 'https://example.com/?a=1&b=2', tags: ['fun', 'kids'] }, { title: 'X', url: 'https://x.com/', tags: [] }]);
  assert.match(html, /^<!DOCTYPE NETSCAPE-Bookmark-file-1>/);
  assert.match(html, /<DT><H3>fun<\/H3>[\s\S]*<A HREF="https:\/\/example.com\/\?a=1&amp;b=2" TAGS="fun,kids">Tom &amp; Jerry &lt;3<\/A>/);
  assert.match(html, /<DT><H3>untagged<\/H3>/);
});

test('refuses links that are not web links, with a friendly message', () => {
  const one = url => run({ bookmarks: [{ title: 'T', url, tags: '' }] });
  assert.throws(() => one('javascript:alert(1)'), /Row 1: only http and https/);
  assert.throws(() => one('my site'), /cannot contain spaces/);
  assert.throws(() => one('intranet'), /no proper site name/);
  assert.throws(() => one(''), /Row 1: paste the link/);
  assert.throws(() => run({ sort: 'date' }), /valid sort order/);
});
