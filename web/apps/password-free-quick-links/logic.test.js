const test = require('node:test');
const assert = require('node:assert/strict');
const { spec } = require('./logic.js');
const base = {};
for (const i of spec.inputs) base[i.id] = JSON.parse(JSON.stringify(i.value));
const run = o => spec.compute(Object.assign({}, base, o));
const item = (r, label) => (r.items.find(i => i.label === label) || {}).value;

test('example: 4 links in 3 groups, in the order typed, as one HTML file with no scripts', () => {
  const r = run({});
  assert.equal(item(r, 'Your start page'), '4 links in 3 groups');
  assert.match(r.text, /^<!doctype html>/);
  assert.match(r.text, /<section><h2>Daily<\/h2><ul>\n<li><a href="https:\/\/www.dawn.com\/">Dawn News<\/a><\/li>\n<li><a href="https:\/\/www.pmd.gov.pk\/">Weather \(PMD\)<\/a><\/li>\n<\/ul><\/section>/);
  assert.ok(r.text.indexOf('<h2>Daily</h2>') < r.text.indexOf('<h2>Bills and tax</h2>'));
  assert.doesNotMatch(r.text, /<script/i);
  assert.match(r.text, /<form action="https:\/\/duckduckgo.com\/" method="get"><input name="q"/);
  assert.match(item(r, 'File size'), /^\d+\.\d KB, runs no scripts$/);
  assert.deepEqual(r.table.rows[2], ['Bills and tax', 'FBR IRIS', 'https://iris.fbr.gov.pk/']);
});

test('options: new tab with noopener, dark look, Google or no search box', () => {
  const r = run({ newTab: true, theme: 'dark', search: 'google' });
  assert.match(r.text, /<a href="https:\/\/mail.google.com\/" target="_blank" rel="noopener noreferrer">Gmail<\/a>/);
  assert.match(r.text, /background:#15181e/);
  assert.match(r.text, /action="https:\/\/www.google.com\/search"/);
  assert.doesNotMatch(run({ search: 'none' }).text, /<form/);
});

test('names are escaped, a blank name uses the site, a blank group is "Links", repeats are found', () => {
  const r = run({ links: [{ group: '', name: '<b>Me & "you"</b>', url: 'example.com' }, { group: '', name: '', url: 'http://www.example.com/' }] });
  assert.match(r.text, /<h2>Links<\/h2>/);
  assert.match(r.text, />&lt;b&gt;Me &amp; &quot;you&quot;&lt;\/b&gt;<\/a>/);
  assert.match(r.text, />example.com<\/a>/);
  assert.equal(item(r, 'Repeated links'), 'row 2 repeats row 1');
  assert.match(run({ links: [] }).items[0].value, /None yet/);
});

test('refuses links that are not web links and bad options, with a friendly message', () => {
  const one = url => run({ links: [{ group: 'A', name: 'x', url }] });
  assert.throws(() => one('javascript:alert(1)'), /Row 1: only http and https/);
  assert.throws(() => one('ftp://files.example.com'), /only http and https/);
  assert.throws(() => one(''), /Row 1: paste the link/);
  assert.throws(() => one('my bank'), /cannot contain spaces/);
  assert.throws(() => run({ theme: 'blue' }), /valid look/);
  assert.throws(() => run({ title: 'x'.repeat(81) }), /under 80 characters/);
});
