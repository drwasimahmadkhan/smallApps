const test = require('node:test');
const assert = require('node:assert/strict');
const { resolveNames, build, mayOverlap, spec, T } = require('./logic.js');
const form = { templates: '', os: 'none', editor: 'none', custom: '' };

test('names and short forms resolve, repeats once', () => {
  assert.deepEqual(resolveNames('js, Python, py, C++\nvisual studio'), ['node', 'python', 'c', 'dotnet']);
});
test('repeated rules are dropped once already written', () => {
  const r = build([{ title: 'A', rules: ['build/', '*.log'] }, { title: 'B', rules: ['build/', 'out/'] }]);
  assert.equal(r.text, '# A\nbuild/\n*.log\n\n# B\nout/\n');
  assert.equal(r.removed, 1);
  assert.equal(r.rules, 3);
});
test('a repeat after a ! rule is kept, so the result does not change', () => {
  // "*.log", "!keep.log", "*.log" ignores keep.log again; dropping the second *.log would un-ignore it.
  const r = build([{ title: 'A', rules: ['*.log', '!keep.log'] }, { title: 'B', rules: ['*.log'] }]);
  assert.equal(r.text, '# A\n*.log\n!keep.log\n\n# B\n*.log\n');
  assert.equal(r.removed, 0);
});
test('node + python with all OS files and VS Code (defaults)', () => {
  const d = {}; spec.inputs.forEach(i => { d[i.id] = i.value; });
  const r = spec.compute(d);
  assert.equal(r.items[0].value, 'Node, Python, macOS, Windows, Linux, VS Code');
  // Python repeats build/, dist/ and .env from Node. Node's "!.env.example" sits in between but cannot touch
  // build/, dist/ or a file named exactly .env, so all three repeats go.
  assert.equal(r.items[2].value, '3');
  assert.ok(r.text.startsWith('# Node\nnode_modules/\n'));
  assert.ok(r.text.endsWith('# Project specific\nuploads/\n*.sqlite\n'));
  assert.equal(r.filename, '.gitignore');
});
test('overlap check between a rule and a ! rule', () => {
  assert.equal(mayOverlap('*.log', '!keep.log'), true);
  assert.equal(mayOverlap('build/', '!build/keep.txt'), true);
  assert.equal(mayOverlap('.env', '!.env.example'), false);
  assert.equal(mayOverlap('.env.*', '!.env.example'), true);
  assert.equal(mayOverlap('build/', '!.vscode/settings.json'), false);
});
test('every template has a title and real rules', () => {
  for (const k of Object.keys(T)) { assert.ok(T[k].length >= 4, k); assert.ok(!T[k].slice(1).some(x => /\s$/.test(x)), k); }
  assert.equal(Object.keys(T).length, 21);
});
test('refuses bad input with friendly messages', () => {
  assert.throws(() => spec.compute({ ...form, templates: 'cobol' }), /not a template/);
  assert.throws(() => spec.compute(form), /at least one template/);
  assert.throws(() => spec.compute({ ...form, templates: 'go', custom: ' secret.txt' }), /starts with a space/);
  assert.throws(() => spec.compute({ ...form, templates: 'go', os: 'beos' }), /operating system/);
});
