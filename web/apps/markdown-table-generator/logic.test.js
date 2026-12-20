const test = require('node:test');
const assert = require('node:assert/strict');
const { toMarkdown, parsePasted, parseAlign, width, spec } = require('./logic.js');
const form = { grid: [], paste: '', align: '', header: true, pretty: true };

test('defaults: padded with left/right alignment, worked out by hand', () => {
  const d = {}; spec.inputs.forEach(i => { d[i.id] = JSON.parse(JSON.stringify(i.value)); });
  assert.equal(spec.compute(d).text,
    '| Item   | Qty | Price (Rs) |\n' +
    '| :----- | --: | ---------: |\n' +
    '| Chai   |   2 |        120 |\n' +
    '| Samosa |   4 |        200 |\n');
});
test('compact output and centre alignment', () => {
  assert.equal(toMarkdown([['a', 'b'], ['1', '2']], ['center', ''], false), '| a | b |\n| :---: | ---- |\n| 1 | 2 |\n');
  assert.equal(toMarkdown([['Name'], ['Al']], ['center'], true), '| Name |\n| :--: |\n|  Al  |\n');
});
test('pipes and line breaks in cells are escaped; ragged rows padded', () => {
  assert.equal(toMarkdown([['x', 'y'], ['a|b'], ['line1\nline2', 'z']], [], false), '| x | y |\n| ---- | ---- |\n| a\\|b |  |\n| line1<br>line2 | z |\n');
});
test('paste from Excel (tabs), CSV, or a Markdown table to tidy', () => {
  assert.deepEqual(parsePasted('Name\tCity\nAli\tLahore').rows, [['Name', 'City'], ['Ali', 'Lahore']]);
  assert.deepEqual(parsePasted('a,"b, c"\n1,2').rows, [['a', 'b, c'], ['1', '2']]);
  const md = parsePasted('|Name|Amount|\n|:--|--:|\n|Ali \\| Sara|5|');
  assert.deepEqual(md.rows, [['Name', 'Amount'], ['Ali | Sara', '5']]);
  assert.deepEqual(md.align, ['left', 'right']);
  assert.equal(spec.compute({ ...form, paste: '|Name|Amount|\n|:--|--:|\n|Ali|5|' }).text, '| Name | Amount |\n| :--- | -----: |\n| Ali  |      5 |\n');
});
test('wide characters count as two columns; no header row adds Column labels', () => {
  assert.equal(width('中文'), 4);
  assert.equal(width('é'), 1);
  assert.equal(width('😀'), 2);
  const r = spec.compute({ ...form, paste: 'x,y', header: false });
  assert.equal(r.text, '| Column 1 | Column 2 |\n| -------- | -------- |\n| x        | y        |\n');
});
test('refuses bad input with friendly messages', () => {
  assert.throws(() => spec.compute(form), /Type something/);
  assert.throws(() => parseAlign('left, sideways', 2), /"sideways" should be left, center or right/);
  assert.throws(() => parseAlign('l r c', 2), /3 alignments for 2 columns/);
  assert.throws(() => spec.compute({ ...form, paste: 'a,"b\n1,2' }), /unclosed quote/);
});
test('semicolon CSV from European Excel is detected', () => {
  assert.deepEqual(parsePasted('Name;Amount\nAli;1,5').rows, [['Name', 'Amount'], ['Ali', '1,5']]);
});
