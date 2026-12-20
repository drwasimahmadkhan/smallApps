const test = require('node:test');
const assert = require('node:assert/strict');
const { lookup, lookupOne, configLines, TYPES, spec } = require('./logic.js');
const mime = q => lookupOne(q).mime;

test('extensions and file names give the registered type', () => {
  assert.equal(mime('pdf'), 'application/pdf');
  assert.equal(mime('Photo.JPG'), 'image/jpeg');
  assert.equal(mime('C:\\Users\\Ali\\report.final.docx'), 'application/vnd.openxmlformats-officedocument.wordprocessingml.document');
  assert.equal(mime('.mjs'), 'text/javascript');
  assert.equal(mime('song.mp3'), 'audio/mpeg');
  assert.equal(mime('font.woff2'), 'font/woff2');
  assert.equal(mime('backup.tar.gz'), 'application/gzip');
  assert.equal(mime('config.yml'), 'application/yaml');
  // no extension appears twice in the table
  const exts = [].concat(...TYPES.map(t => t[0]));
  assert.equal(new Set(exts).size, exts.length);
});

test('reverse lookup and old aliases', () => {
  const js = lookupOne('application/javascript');
  assert.equal(js.mime, 'text/javascript');
  assert.deepEqual(js.exts, ['js', 'mjs']);
  assert.match(js.note, /old or wrong name/);
  assert.deepEqual(lookupOne('image/jpeg; charset=binary').exts, ['jpg', 'jpeg', 'jpe', 'jfif']);
  assert.equal(lookupOne('image/jpg').mime, 'image/jpeg');
  assert.equal(lookupOne('application/x-unknown').found, false);
});

test('unknown extensions fall back to octet-stream and say so', () => {
  const r = lookupOne('data.xyz');
  assert.equal(r.found, false);
  assert.equal(r.mime, 'application/octet-stream');
  assert.match(r.note, /\.xyz is not in this list/);
});

test('header, nginx and Apache lines', () => {
  const rs = lookup('a.css b.html c.htm d.png');
  assert.equal(configLines(rs, 'header'), 'Content-Type: text/css; charset=utf-8\nContent-Type: text/html; charset=utf-8\nContent-Type: image/png');
  assert.equal(configLines(rs, 'nginx'), 'types {\n    text/css  css;\n    text/html  html htm;\n    image/png  png;\n}');
  assert.equal(configLines(rs, 'apache'), 'AddType text/css .css\nAddType text/html .html .htm\nAddType image/png .png');
});

test('defaults and full lists', () => {
  const d = {}; spec.inputs.forEach(i => { d[i.id] = i.value; });
  const r = spec.compute(d);
  assert.equal(r.items[0].value, 'application/pdf');
  assert.equal(r.items[1].value, '4 of 4 typed');
  assert.deepEqual(r.table.rows.map(x => x[1]), ['application/pdf', 'image/webp', 'application/vnd.openxmlformats-officedocument.wordprocessingml.document', 'text/javascript']);
  const fonts = spec.compute({ q: '', format: 'apache', kind: 'font' });
  assert.equal(fonts.table.rows.length, 5);
});

test('refuses empty or malformed input with friendly messages', () => {
  assert.throws(() => lookup('  '), /Type a file name/);
  assert.throws(() => lookupOne('image/'), /not a MIME type/);
  assert.throws(() => lookupOne('file<>.txt'), /not a file name/);
  assert.throws(() => lookupOne('report.'), /ends with a dot/);
  assert.throws(() => spec.compute({ q: 'pdf', format: 'iis', kind: 'none' }), /output format/);
});
