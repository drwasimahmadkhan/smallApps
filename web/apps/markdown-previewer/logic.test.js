const test = require('node:test');
const assert = require('node:assert/strict');
const { toHtml, toPlainText, spec } = require('./logic.js');
const h = md => toHtml(md, {}).html;

// Expected HTML below is the reference output of the CommonMark / GitHub (GFM) specifications for these examples.
test('CommonMark blocks: headings, code, quote, rule, setext', () => {
  assert.equal(h('# foo'), '<h1>foo</h1>\n');
  assert.equal(h('Foo\n==='), '<h1>Foo</h1>\n');
  assert.equal(h('```js\nlet a = 1 < 2;\n```'), '<pre><code class="language-js">let a = 1 &lt; 2;\n</code></pre>\n');
  assert.equal(h('    code\n    more'), '<pre><code>code\nmore\n</code></pre>\n');
  assert.equal(h('> quote'), '<blockquote>\n<p>quote</p>\n</blockquote>\n');
  assert.equal(h('***'), '<hr />\n');
});
test('CommonMark inlines: links, images, emphasis, code, hard break', () => {
  assert.equal(h('[link](/uri "title")'), '<p><a href="/uri" title="title">link</a></p>\n');
  assert.equal(h('![foo](/url "title")'), '<p><img src="/url" alt="foo" title="title" /></p>\n');
  assert.equal(h('foo  \nbar'), '<p>foo<br />\nbar</p>\n');
  assert.equal(h('**bold** *em* `a<b` ~~gone~~'), '<p><strong>bold</strong> <em>em</em> <code>a&lt;b</code> <del>gone</del></p>\n');
  assert.equal(h('snake_case_word and _em_ and \\*not em\\*'), '<p>snake_case_word and <em>em</em> and *not em*</p>\n');
  assert.equal(h('[foo][bar]\n\n[bar]: /url "t"'), '<p><a href="/url" title="t">foo</a></p>\n');
});
test('lists: tight, nested, loose, ordered start, task items', () => {
  assert.equal(h('- a\n- b\n  - c'), '<ul>\n<li>a</li>\n<li>b\n<ul>\n<li>c</li>\n</ul>\n</li>\n</ul>\n');
  assert.equal(h('- a\n\n- b'), '<ul>\n<li>\n<p>a</p>\n</li>\n<li>\n<p>b</p>\n</li>\n</ul>\n');
  assert.equal(h('3. a'), '<ol start="3">\n<li>a</li>\n</ol>\n');
  assert.equal(h('- [ ] todo\n- [x] done'), '<ul>\n<li><input type="checkbox" disabled="" /> todo</li>\n<li><input type="checkbox" disabled="" checked="" /> done</li>\n</ul>\n');
});
test('GFM table with alignment', () => {
  assert.equal(h('| foo | bar |\n| :-: | --: |\n| baz | bim |'), '<table>\n<thead>\n<tr>\n<th align="center">foo</th>\n<th align="right">bar</th>\n</tr>\n</thead>\n<tbody>\n<tr>\n<td align="center">baz</td>\n<td align="right">bim</td>\n</tr>\n</tbody>\n</table>\n');
});
test('safety: raw HTML shown as text, javascript: links disabled', () => {
  assert.equal(h('<script>alert(1)</script>'), '<p>&lt;script&gt;alert(1)&lt;/script&gt;</p>\n');
  const r = toHtml('[x](javascript:alert(1)) [y](JAVASCRIPT:alert(1)) ![z](data:image/svg+xml;x)', {});
  assert.equal(r.html, '<p><a href="#">x</a> <a href="#">y</a> <img src="#" alt="z" /></p>\n');
  assert.equal(r.stats.blocked, 3);
  assert.equal(h('Go to https://example.com/a.'), '<p>Go to <a href="https://example.com/a">https://example.com/a</a>.</p>\n');
});
test('heading anchors, outline, reading view and word count', () => {
  assert.equal(toHtml('# A b!\n## A b', { ids: true }).html, '<h1 id="a-b">A b!</h1>\n<h2 id="a-b-1">A b</h2>\n');
  assert.equal(toPlainText(h('# Title\n\n- one\n- two\n\n1. x')), 'Title\n=====\n\n• one\n• two\n\n1. x\n');
  const r = spec.compute({ md: 'Two words', output: 'text', ids: true });
  assert.equal(r.items[0].value, '2');
  assert.equal(r.text, 'Two words\n');
});
test('refuses empty input and unknown output', () => {
  assert.throws(() => spec.compute({ md: '  \n ', output: 'html', ids: true }), /Write or paste some Markdown/);
  assert.throws(() => spec.compute({ md: '# a', output: 'pdf', ids: true }), /Choose what to show/);
});
test('re-audit: reading view keeps link targets, image alt text and quote markers', () => {
  assert.equal(toPlainText(h('See [the map](https://example.com/map) and ![logo](l.png)')), 'See the map (https://example.com/map) and [image: logo]\n');
  assert.equal(toPlainText(h('Bare https://example.com/x stays once')), 'Bare https://example.com/x stays once\n');
  assert.equal(toPlainText(h('> quoted\n> line\n\nafter')), '> quoted\n> line\n\nafter\n');
});
test('re-audit: word count is what a reader sees (no URLs, titles or markup)', () => {
  // "See the weather or call 1122" = 6 words; the URL and its title are not counted; 45,000 is one word
  assert.equal(spec.compute({ md: 'See [the weather](https://example.com/weather "Forecast") or `call 1122`', output: 'html', ids: false }).items[0].value, '6');
  assert.equal(spec.compute({ md: 'Budget Rs 45,000.\n\n```\nnot counted here\n```', output: 'html', ids: false }).items[0].value, '3');
  // the default trip plan, counted by hand: 3 + 8 + 2 + 12 + 7 + 7 + 9 = 48 words
  const d = Object.fromEntries(spec.inputs.map(i => [i.id, i.value]));
  assert.equal(spec.compute(d).items[0].value, '48');
});
