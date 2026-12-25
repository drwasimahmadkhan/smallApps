const test = require('node:test');
const assert = require('node:assert/strict');
const { convert, decode, spec } = require('./logic.js');
const md = (h, o) => convert(h, o).markdown;

test('defaults: heading, paragraph with link, nested list, table and code block', () => {
  const d = {}; spec.inputs.forEach(i => { d[i.id] = i.value; });
  const r = spec.compute(d);
  assert.equal(r.text, '# Ramzan timetable\n\n' +
    'Sehri and iftar times for **Lahore**. See the [full list](https://example.com/timings "Full list").\n\n' +
    '- Bring dates & water\n- Check *local* times\n  - Times change daily\n\n' +
    '| Day | Sehri | Iftar |\n| --- | --- | --- |\n| 1 | 04:52 | 18:01 |\n\n' +
    '```bash\ncurl -s https://example.com/api\n```');
  assert.deepEqual(r.items.slice(1).map(i => i.value), ['1', '1', '0', '2', '1', '1']); // the nested list counts as a second list
});

test('inline formatting, whitespace and line breaks', () => {
  assert.equal(md('<p>Hello <b> world </b>and <i>you</i><s>old</s></p>'), 'Hello **world** and *you*~~old~~');
  assert.equal(md('<p>  a\n   b  </p>'), 'a b');
  assert.equal(md('<p>Line one<br>Line two</p>'), 'Line one  \nLine two');
  // CommonMark: a backtick inside needs a double fence; spaces are added only when the code starts or ends with a backtick
  assert.equal(md('<p><code>a`b</code> and <code>x</code> <code>`tick</code></p>'), '``a`b`` and `x` `` `tick ``');
  assert.equal(md('<p><b>b</b> <em>e</em></p>', { emphasis: '_' }), '__b__ _e_');
  assert.equal(md('<img src="logo.png" alt="Logo"> <a href="my file.pdf">doc</a>'), '![Logo](logo.png) [doc](<my file.pdf>)');
});

test('lists: nesting, start numbers, browser-style missing end tags, task boxes', () => {
  assert.equal(md('<ul><li>One</li><li>Two<ul><li>Sub</li></ul></li></ul><ol start="3"><li>a</li><li>b</li></ol>'), '- One\n- Two\n  - Sub\n\n3. a\n4. b');
  assert.equal(md('<p>one<p>two<ul><li>a<li>b</ul>'), 'one\n\ntwo\n\n- a\n- b');
  assert.equal(md('<ol><li>Step<ol><li>Inner</li></ol></li></ol>', { bullet: '*' }), '1. Step\n   1. Inner');
  assert.equal(md('<ul><li><input type="checkbox" checked> done</li><li><input type="checkbox"> todo</li></ul>', { bullet: '*' }), '* [x] done\n* [ ] todo');
});

test('quotes, code, tables, entities and dropped content', () => {
  assert.equal(md('<blockquote><p>Quote</p><p>Two</p></blockquote>'), '> Quote\n>\n> Two');
  assert.equal(md('<pre>\nif (a &lt; b) {\n  go();\n}\n</pre>'), '```\nif (a < b) {\n  go();\n}\n```');
  assert.equal(md('<table><thead><tr><th>A|B</th><th>C</th></tr></thead><tbody><tr><td>1</td></tr></tbody></table>'), '| A\\|B | C |\n| --- | --- |\n| 1 |  |');
  assert.equal(decode('&copy; 2026 &amp; &#x41;&#66; &bogus;'), '© 2026 & AB &bogus;');
  assert.equal(md('<style>p{color:red}</style><script>alert("<p>x</p>")</script><!-- note --><p>Kept</p>'), 'Kept');
});

test('escaping Markdown characters in plain text', () => {
  assert.equal(md('<p>1. not a list * star_name [x] &lt;b&gt;</p>'), '1\\. not a list \\* star\\_name \\[x\\] \\<b>');
  assert.equal(md('<h2># tag</h2><p>- dash</p>'), '## \\# tag\n\n\\- dash');
  assert.equal(md('<p>a*b</p>', { escape: false }), 'a*b');
});

test('reference-style links collect URLs at the end', () => {
  assert.equal(md('<p><a href="/a">A</a> <a href="/b" title="Bee">B</a> <a href="/a">again</a></p>', { links: 'reference' }),
    '[A][1] [B][2] [again][1]\n\n[1]: /a\n[2]: /b "Bee"');
});

test('refuses empty input and unknown options with friendly messages', () => {
  assert.throws(() => convert('   '), /Paste some HTML/);
  assert.throws(() => convert('<p>x</p>', { bullet: '~' }), /bullet character/);
  assert.throws(() => convert('<p>x</p>', { links: 'footnote' }), /inline or reference/);
  assert.throws(() => convert('<b></b><script>x()</script>'), /No text, links or images/);
  assert.equal(md('plain text, no tags'), 'plain text, no tags');
});
test('blank lines inside a code block are kept exactly', () => {
  assert.equal(convert('<p>x</p><pre>a\n\n\n\nb</pre>').markdown, 'x\n\n```\na\n\n\n\nb\n```');
});
test('table rows survive when </td>, </tr> and </thead> are left out, as HTML allows', () => {
  const want = '| A | B |\n| --- | --- |\n| 1 | 2 |\n| 3 | 4 |';
  assert.equal(convert('<table><tr><th>A<th>B<tr><td>1<td>2<tr><td>3<td>4</table>').markdown, want);
  assert.equal(convert('<table><thead><tr><th>A<th>B<tbody><tr><td>1<td>2<tr><td>3<td>4</table>').markdown, want);
});
test('a line break at the edge of bold text stays outside the ** marks, or the bold would not work', () => {
  assert.equal(convert('<p>a <strong>b<br></strong>c</p>').markdown, 'a **b**  \nc');
});
