const test = require('node:test');
const assert = require('node:assert/strict');
const { parseYaml, convert, spec } = require('./logic.js');
const y = text => JSON.parse(convert(text, 'yaml2json', 2).text);

test('maps, lists, flow style and comments (YAML 1.2 spec examples)', () => {
  assert.deepEqual(y('hr:  65    # Home runs\navg: 0.278 # Batting average\nrbi: 147'), { hr: 65, avg: 0.278, rbi: 147 });
  assert.deepEqual(y('- Mark McGwire\n- Sammy Sosa\n- Ken Griffey'), ['Mark McGwire', 'Sammy Sosa', 'Ken Griffey']);
  assert.deepEqual(y('-\n  name: Mark McGwire\n  hr:   65\n- name: Sammy Sosa\n  hr: 63'), [{ name: 'Mark McGwire', hr: 65 }, { name: 'Sammy Sosa', hr: 63 }]);
  assert.deepEqual(y('key:\n- a\n- b\nflow: [1, {c: d}, "x, y"]'), { key: ['a', 'b'], flow: [1, { c: 'd' }, 'x, y'] });
});
test('scalars: YAML 1.2 types, quotes, escapes', () => {
  assert.deepEqual(y('a: 007\nb: 0x1F\nc: 1.5e3\nd: ~\ne: yes\nf: "2"\ng: \'it\'\'s\'\nh: "tab\\there \\u00e9"\ni: true\nj: 2026-12-16'),
    { a: 7, b: 31, c: 1500, d: null, e: 'yes', f: '2', g: "it's", h: 'tab\there é', i: true, j: '2026-12-16' });
  assert.equal(convert('big: 12345678901234567890', 'yaml2json', 2).text, '{\n  "big": 12345678901234567890\n}\n');
});
test('block text: literal, folded and chomping (spec 8.1-8.2)', () => {
  assert.deepEqual(y('lit: |\n  a\n   b\n\n  c\nfold: >\n  one\n  two\n\n  three\nkeep: |+\n  x\n\nstrip: >-\n  y\nend: 1'),
    { lit: 'a\n b\n\nc\n', fold: 'one two\nthree\n', keep: 'x\n\n', strip: 'y', end: 1 });
  assert.deepEqual(y('multi: this is\n  a long\n  value'), { multi: 'this is a long value' });
});
test('anchors, aliases, merge keys and several documents', () => {
  assert.deepEqual(y('base: &b {x: 1, y: 2}\nuse:\n  <<: *b\n  y: 3\nlist: [*b]'), { base: { x: 1, y: 2 }, use: { x: 1, y: 3 }, list: [{ x: 1, y: 2 }] });
  assert.deepEqual(y('---\na: 1\n---\nb: 2\n'), [{ a: 1 }, { b: 2 }]);
  const d = {}; spec.inputs.forEach(i => { d[i.id] = i.value; });
  const r = spec.compute(d);
  const j = JSON.parse(r.text);
  assert.deepEqual(j.services.web.environment, { TZ: 'Asia/Karachi', DEBUG: 'false', APP_NAME: 'Rasheed Traders' });
  assert.equal(j.notes, 'Backups run at 2 am.\nAsk Sana before changing ports.\n');
  assert.equal(r.items[0].value, 'YAML → JSON');
});
test('JSON → YAML quotes risky text and round-trips', () => {
  const src = '{"a":"yes","b":"","c":"8080:80","d":"multi\\nline\\n","e":[],"f":{"y":null},"g":[[1,2],{"x":"#tag"}],"h":12345678901234567890}';
  const yaml = convert(src, 'auto', 2).text;
  assert.equal(yaml, 'a: "yes"\nb: ""\nc: "8080:80"\nd: |\n  multi\n  line\ne: []\nf:\n  "y": null\ng:\n  - - 1\n    - 2\n  - x: "#tag"\nh: 12345678901234567890\n');
  assert.equal(convert(yaml, 'auto', 2).text, '{\n  "a": "yes",\n  "b": "",\n  "c": "8080:80",\n  "d": "multi\\nline\\n",\n  "e": [],\n  "f": {\n    "y": null\n  },\n  "g": [\n    [\n      1,\n      2\n    ],\n    {\n      "x": "#tag"\n    }\n  ],\n  "h": 12345678901234567890\n}\n');
});
test('refuses bad input with line numbers', () => {
  assert.throws(() => parseYaml('a: 1\na: 2'), /Line 2: the key "a" appears twice/);
  assert.throws(() => parseYaml('a:\n  b: 1\n   c: 2'), /Line 3: found "c: 2"/);
  assert.throws(() => parseYaml('a:\n\tb: 1'), /Line 2: use spaces, not tabs/);
  assert.throws(() => parseYaml('a: [1, 2'), /never closed/);
  assert.throws(() => parseYaml('a: *nope'), /anchor &nope that was not defined/);
  assert.throws(() => parseYaml('a: !Ref x'), /tags like !Ref are not supported/);
  assert.throws(() => parseYaml('a: .inf'), /cannot be written in JSON/);
  assert.throws(() => convert('{"a": 1,}', 'json2yaml', 2), /not valid JSON/);
  assert.throws(() => convert('   ', 'auto', 2), /Paste some YAML or JSON/);
});
