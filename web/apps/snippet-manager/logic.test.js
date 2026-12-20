const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, parseLibrary, vscodeJson } = require('./logic.js');
const base = {};
for (const i of spec.inputs) base[i.id] = i.value;
const run = o => spec.compute(Object.assign({}, base, o));
const item = (r, label) => (r.items.find(i => i.label === label) || {}).value;

test('example library: 3 snippets with 1, 1 and 4 lines; languages and tags', () => {
  const r = run({});
  assert.equal(item(r, 'Snippets'), '3');
  assert.equal(item(r, 'Languages'), 'bash, js, python');
  assert.equal(item(r, 'Tags'), '#csv #files #format #git #money');
  assert.deepEqual(r.table.rows.map(x => [x[1], x[2], x[4]]), [['Git: undo last commit, keep changes', 'bash', 1], ['Format rupees', 'js', 1], ['Read a CSV file', 'python', 4]]);
});

test('search by words and #tag, language filter, and opening one keeps its indentation', () => {
  assert.equal(item(run({ search: '#git' }), 'Snippets'), '1 shown of 3');
  assert.equal(item(run({ search: '#gi' }), 'Snippets'), '0 shown of 3'); // a #tag must match exactly
  assert.equal(item(run({ search: 'reader print' }), 'Snippets'), '1 shown of 3');
  assert.equal(item(run({ lang: 'Python' }), 'Snippets'), '1 shown of 3');
  const o = run({ open: '3' });
  assert.equal(o.text, "import csv\nwith open('data.csv', newline='') as f:\n    for row in csv.reader(f):\n        print(row)");
  assert.equal(o.items[0].label, 'Open: 3. Read a CSV file');
});

test('VS Code export escapes $ so it is pasted as written', () => {
  const lib = parseLibrary('### Home dir [bash] #shell\necho $HOME\n### Home dir\necho ${PWD}');
  const j = JSON.parse(vscodeJson(lib));
  assert.deepEqual(j['Home dir'], { prefix: 'home-dir', body: ['echo \\$HOME'], description: 'bash #shell' });
  assert.deepEqual(j['Home dir (2)'].body, ['echo \\${PWD}']);
  const r = run({ library: '### Home dir\necho 1\n### home dir\n### C# basics [csharp]\nConsole.WriteLine(1);' });
  assert.equal(item(r, 'Same title twice'), '"home dir" (snippets 1 and 2)');
  assert.equal(item(r, 'No code yet'), 'snippet 2');
  assert.equal(r.table.rows[2][1], 'C# basics'); // # inside a word is not a tag
});

test('an empty library is a friendly prompt', () => {
  assert.match(run({ library: '\n\n' }).items[0].value, /None yet/);
});

test('refuses text before the first title, a title-less header and a missing number', () => {
  assert.throws(() => run({ library: 'print(1)\n### A\nx' }), /Line 1: start the library with a title line/);
  assert.throws(() => run({ library: '### [js] #x\ncode' }), /Line 1: give the snippet a title/);
  assert.throws(() => run({ open: '4' }), /at most 3/);
  assert.throws(() => run({ open: 'first' }), /valid number/);
  assert.throws(() => run({ export: 'zip' }), /valid download format/);
});
