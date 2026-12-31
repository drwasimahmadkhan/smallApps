const test = require('node:test');
const assert = require('node:assert/strict');
const T = require('./tools.js');
const A = require('./answer.js');
const Core = require('../../shared/suite-core.js');
const app = slug => require('../../apps/' + slug + '/logic.js');
const facts = more => { const me = {}; Object.keys(T.PROFILE).forEach(k => { me[k] = Core.defaultOf(T.PROFILE[k]); }); return Object.assign(me, more); };
const parts = [];
for (const tool of T.tools) for (const tab of tool.tabs) for (const part of tab.parts) parts.push({ tool, tab, part, name: `${tool.id}/${tab.id}/${Core.partKey(part)}` });
const find = name => { const p = parts.find(x => x.name === name); assert.ok(p, name); return p; };
/** The part's result as the page works it out (awaited when the app works in the background), with what is typed once in `me`. */
function run(name, shared, own, more) {
  const p = find(name), me = facts(more), list = Core.sharedInputs(p.tab, app), s = Core.defaults(list, me);
  list.forEach(i => { if (i.me) s[i.id] = me[i.me]; });
  Object.assign(s, shared);
  const inputs = Core.ownInputs(p.part, p.tab, app, me), o = Core.defaults(inputs, me);
  inputs.forEach(i => { if (i.me) o[i.id] = me[i.me]; });
  if (p.tab.check) p.tab.check(Core.plain(list, s), me);
  return Core.compute(p.part, p.tab, app, s, Object.assign(o, own), me);
}
const item = (r, label) => { const i = r.items.find(x => (label instanceof RegExp ? label.test(x.label) : x.label === label)); assert.ok(i, `no ${label} in ${r.items.map(x => x.label)}`); return i.value; };
const refuses = (fn, re) => assert.throws(fn, e => e.name === 'InputError' && re.test(e.message));
const APPS = 74;

test('every Developer Tools and Security & Privacy app is here, once, and in no other suite', () => {
  const here = Core.appsOf(T.tools), others = new Set(['money', 'health', 'text-writing', 'calculator-converter'].flatMap(id => { const o = require(`../${id}/tools.js`); return Core.appsOf(o.tools, o.meta.apps); }));
  const all = require('../../../catalog/ideas.json').ideas.filter(i => i.platform === 'web' && ['Developer Tools', 'Security & Privacy'].includes(i.category)).map(i => i.slug);
  assert.equal(here.length, APPS); assert.equal(new Set(here).size, APPS);
  assert.deepEqual(all.filter(s => !here.includes(s)), ['number-base-converter']); // already in the Calculator & Converter suite
  assert.ok(others.has('number-base-converter'));
  assert.deepEqual(here.filter(s => !all.includes(s)), []);
  assert.deepEqual(here.filter(s => others.has(s)), []);
  assert.equal(T.tools.length, 14);
});

test('every option of every app can still be set: each input is asked for or comes from a shared box', () => {
  for (const p of parts) {
    assert.equal(p.part.fix, undefined, p.name); assert.equal(p.part.hide, undefined, p.name); assert.equal(p.part.when, undefined, p.name);
    const me = facts(), asked = new Set(Core.ownInputs(p.part, p.tab, app, me).map(i => i.id));
    const given = Object.keys(p.part.from ? p.part.from(Core.defaults(Core.sharedInputs(p.tab, app), me), {}, me) : {});
    for (const i of app(p.part.app).spec.inputs) assert.ok(asked.has(i.id) || given.includes(i.id), `${p.name}: ${i.id}`);
  }
});

test('every part gives an answer for the example, and an empty shared box is met with one friendly line', async () => {
  for (const p of parts) assert.ok((await run(p.name)).items.length > 0, p.name);
  refuses(() => run('data/json/json-formatter-and-validator', { json: ' ' }), /^Type or paste your JSON in the box first\.$/);
  refuses(() => run('tables/csv/csv-viewer', { csv: '' }), /^Type or paste a table in the box first\.$/);
  refuses(() => run('encode/unicode/string-length-counter', { text: '\n' }), /^Type or paste some text in the box first\.$/);
  refuses(() => run('passwords/check/password-strength-meter', { pw: '' }), /^Type or paste a password in the box first\.$/);
  refuses(() => run('encode/text/base64-encoder-decoder', { text: '' }), /^Type or paste text or code in the box first\.$/);
  // Bad input gets the app's own message, not a crash.
  refuses(() => run('data/json/json-formatter-and-validator', { json: '{"a": 1,}' }), /\S/);
  refuses(() => run('network/subnet/ip-subnet-calculator', null, { addr: '300.1.1.1/24' }), /\S/);
  refuses(() => run('project/chmod/chmod-calculator', null, { value: '789' }), /\S/);
});

test('the suite gives the same answers as the single apps, for every app that is not random', async () => {
  const random = new Set(['password-generator', 'passphrase-generator', 'random-pin-generator', 'uuid-generator', 'text-encryptor-aes', 'qr-code-reader']);
  const plainResult = r => JSON.parse(JSON.stringify(r, (k, v) => (k === 'highlightFirst' ? undefined : v)));
  for (const p of parts.filter(x => !random.has(x.part.app))) {
    const me = facts(), list = Core.sharedInputs(p.tab, app), own = Core.defaults(Core.ownInputs(p.part, p.tab, app, me), me);
    const v = Object.assign(Core.defaults(app(p.part.app).spec.inputs), own, p.part.from ? p.part.from(Core.defaults(list, me), own, me) : {});
    assert.deepEqual(plainResult(await run(p.name)), plainResult(await app(p.part.app).spec.compute(v)), p.name);
  }
});

test('one JSON box is formatted, queried and checked against a schema', () => {
  const json = '{"b":1,"a":[1,2,{"c":"x"}]}';
  assert.equal(run('data/json/json-formatter-and-validator', { json }, { indent: 'min' }).text, '{"b":1,"a":[1,2,{"c":"x"}]}');
  assert.equal(run('data/json/json-formatter-and-validator', { json }, { sort: true, indent: 'min' }).text, '{"a":[1,2,{"c":"x"}],"b":1}');
  assert.equal(item(run('data/json/json-path-tester', { json }, { path: '$.a[2].c' }), 'First match'), '"x"');
  assert.match(item(run('data/json/json-schema-validator', { json }, { schema: '{"type":"object","required":["z"]}' }), 'Result'), /^Not valid: 1 problem/);
  assert.match(item(run('data/json/json-schema-validator'), 'Result'), /^Valid/); // the example matches its schema
});

test('one table becomes sorted rows, JSON and a Markdown table', () => {
  const csv = 'name,qty\nchai,2\nlassi,10';
  const v = run('tables/csv/csv-viewer', { csv }, { sortBy: 'qty', order: 'desc' });
  assert.deepEqual(v.table.rows, [['lassi', '10'], ['chai', '2']]);
  assert.equal(run('tables/csv/csv-to-json-converter', { csv }).text, '[\n  {\n    "name": "chai",\n    "qty": 2\n  },\n  {\n    "name": "lassi",\n    "qty": 10\n  }\n]');
  assert.equal(run('tables/csv/table-to-markdown', { csv }).text, '| name  | qty |\n| ----- | --: |\n| chai  |   2 |\n| lassi |  10 |\n');
  assert.equal(item(run('tables/csv/csv-viewer'), 'Rows'), '6'); // the example opens without the sort column a pasted table would not have
});

test('one text is Base64, URL-encoded, HTML-escaped and escaped for code, each decodable', () => {
  const text = 'a b&"c"<';
  assert.equal(run('encode/text/base64-encoder-decoder', { text: 'hello' }).text, 'aGVsbG8=');
  assert.equal(run('encode/text/base64-encoder-decoder', { text: 'aGVsbG8=' }, { mode: 'decode' }).text, 'hello');
  assert.equal(run('encode/text/url-encoder-decoder', { text }).text, 'a%20b%26%22c%22%3C');
  assert.equal(run('encode/text/url-encoder-decoder', { text: 'a%20b%26c' }, { mode: 'decode' }).text, 'a b&c');
  assert.equal(run('encode/text/html-entity-encoder', { text }).text, 'a b&amp;&quot;c&quot;&lt;');
  assert.equal(run('encode/text/text-escape-tool', { text: 'say "hi"\n' }).text, '"say \\"hi\\"\\n"');
  // 👋🏽 is one character people see, two code points, four UTF-16 units and eight UTF-8 bytes.
  const r = run('encode/unicode/string-length-counter', { text: 'Café 👋🏽' });
  assert.equal(item(r, 'Characters (as you see them)'), '6'); assert.equal(item(r, 'UTF-8 bytes'), '14'); assert.equal(item(r, 'UTF-16 units (JavaScript .length)'), '9');
  assert.ok(run('encode/unicode/unicode-inspector', { text: 'é' }).table.rows.length >= 1);
});

test('hashes, timestamps, permissions and subnets match hand-worked values', async () => {
  const h = await run('hash/text/hash-generator', null, { text: 'abc' });
  assert.equal(item(h, 'MD5'), '900150983cd24fb0d6963f7d28e17f72');
  assert.equal(item(h, 'SHA-256'), 'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad');
  assert.equal(item(run('time/timestamp/unix-timestamp-converter', null, { mode: 'from', ts: '0' }), 'UTC'), '1970-01-01T00:00:00.000Z');
  assert.equal(item(run('time/timestamp/unix-timestamp-converter', null, { mode: 'to', date: '2000-01-01T00:00:00Z' }), 'Unix seconds'), '946684800');
  assert.equal(item(run('project/chmod/chmod-calculator', null, { value: '644' }), 'Symbolic'), 'rw-r--r--');
  const s = run('network/subnet/ip-subnet-calculator', null, { addr: '10.0.0.5/30', split: '' });
  assert.equal(item(s, 'Network address'), '10.0.0.4/30'); assert.equal(item(s, 'Usable hosts'), '2');
  assert.equal(item(run('css/colour/color-converter', null, { text: 'rgb(255, 136, 0)' }), 'HEX'), '#ff8800');
  assert.equal(run('css/colour/color-converter').swatch, '#3554d1'); // drawn beside the codes
  assert.equal(item(run('project/semver/semantic-version-comparator', null, { a: '1.2.3', b: '1.10.0', list: '' }), 'Result'), '1.10.0 is newer');
});

test('a text encrypted in the suite is decrypted again with the same password, and not with another', async () => {
  const sealed = await run('passwords/encrypt/text-encryptor-aes', null, { mode: 'encrypt', text: 'Gate 2 at 5', password: 'river-lamp' });
  assert.equal((await run('passwords/encrypt/text-encryptor-aes', null, { mode: 'decrypt', text: sealed.text, password: 'river-lamp' })).text, 'Gate 2 at 5');
  await assert.rejects(run('passwords/encrypt/text-encryptor-aes', null, { mode: 'decrypt', text: sealed.text, password: 'wrong' }), e => e.name === 'InputError');
});

test('one password is checked for strength and for a leaked database; generators keep their options', () => {
  assert.equal(item(run('passwords/check/password-strength-meter', { pw: 'Pakistan@123' }, { personal: '' }), 'Strength'), 'Weak');
  assert.match(item(run('passwords/check/password-hash-strength-checker', { pw: 'Pakistan@123' }), /^Average time to crack/), /\d/);
  const pw = run('passwords/password/password-generator', null, { length: '20', count: '3', symbols: false, digits: false }).text.split('\n');
  assert.equal(pw.length, 3); for (const x of pw) assert.match(x, /^[A-Za-z]{20}$/);
  assert.match(run('passwords/pin/random-pin-generator', null, { length: '6', count: '1' }).text, /^\d{6}$/);
  assert.match(run('passwords/uuid/uuid-generator', null, { count: '1', version: '7' }).text, /^[0-9a-f]{8}-[0-9a-f]{4}-7[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/);
});

test('the site details typed once start the privacy policy and the terms', () => {
  const more = { name: 'Chai Point', site: 'https://chaipoint.pk/', email: 'help@chaipoint.pk', country: 'United Arab Emirates' };
  const policy = run('legal/privacy/privacy-policy-generator', null, null, more).text, terms = run('legal/terms/terms-of-service-generator', null, null, more).text;
  for (const t of [policy, terms]) { assert.match(t, /Chai Point/); assert.match(t, /help@chaipoint\.pk/); assert.match(t, /United Arab Emirates/); assert.doesNotMatch(t, /Noor Crafts/); }
  assert.match(terms, /https:\/\/chaipoint\.pk\/privacy/); // the privacy link follows the site
});

test('a QR code picture is read by the QR Code Reader, once decoded into pixels', async () => {
  const q = app('qr-code-generator').makeQR('https://example.com/a?b=1', 'M'), n = q.size, scale = 3, W = (n + 8) * scale;
  const data = new Uint8ClampedArray(W * W * 4).fill(255);
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) if (q.modules[y][x]) for (let dy = 0; dy < scale; dy++) for (let dx = 0; dx < scale; dx++) { const i = (((y + 4) * scale + dy) * W + (x + 4) * scale + dx) * 4; data[i] = data[i + 1] = data[i + 2] = 0; }
  const real = T.pictures.read, bytes = new Uint8Array([137, 80, 78, 71]);
  T.pictures.read = b => { assert.equal(b, bytes); return Promise.resolve({ width: W, height: W, data, name: 'image', type: '', size: 4 }); };
  try {
    const r = await run('encode/qr/qr-code-reader', null, { img: bytes });
    assert.match(JSON.stringify(r), /https:\/\/example\.com\/a\?b=1/);
    assert.equal(item(run('encode/qr/qr-code-reader'), 'QR code'), 'Choose a photo or screenshot above'); // no picture yet: no waiting
  } finally { T.pictures.read = real; }
  await assert.rejects(T.pictures.read(new Uint8Array([1, 2, 3])), /cannot read images/); // no canvas here, as in a very old browser
});

test('the search box answers short requests from the apps themselves', () => {
  const a = q => A.answer(q);
  assert.equal(a('base64 hello').value, 'aGVsbG8='); assert.equal(a('hello to base64').value, 'aGVsbG8='); assert.equal(a('decode base64 aGVsbG8=').value, 'hello');
  assert.equal(a('url encode a b&c').value, 'a%20b%26c'); assert.equal(a('url decode a%20b').value, 'a b');
  assert.equal(a('html escape <b>').value, '&lt;b&gt;');
  assert.equal(a('md5 hello').value, '5d41402abc4b2a76b9719d911017c592');
  assert.deepEqual(a('sha256 hello').go, { path: 'hash/text', params: { text: 'hello' } });
  assert.equal(a('chmod 755').value, 'rwxr-xr-x'); assert.equal(a('rw-r--r--').value, '644');
  assert.equal(a('http 404').title, '404 Not Found'); assert.equal(a('404').title, '404 Not Found');
  assert.equal(a('port 5432').value, 'PostgreSQL (TCP)'); assert.equal(a('443').title, 'Port 443'); assert.equal(a('ssh port').value, '22 (TCP)');
  assert.equal(a('mime pdf').value, 'application/pdf');
  assert.equal(a('192.168.1.0/24').value, '192.168.1.1 – 192.168.1.254'); assert.match(a('192.168.1.0/24').extra, /^254 usable hosts/);
  assert.equal(a('#ff8800').value, 'rgb(255, 136, 0)'); assert.equal(a('rgb(255, 136, 0)').value, '#ff8800');
  assert.match(a('cron */15 9-17 * * 1-5').value, /^Every 15 minutes, between 09:00 and 17:59, on Monday to Friday/);
  assert.equal(a('0 9 * * 1-5').go.path, 'time/explain');
  assert.equal(a('1700000000').value, '2023-11-14T22:13:20.000Z'); assert.equal(a('timestamp 2000-01-01T00:00:00Z').value, '946684800');
  assert.match(a('now').value, /^\d{10}$/);
  assert.equal(a('03001234567'), null); // a phone number is not a timestamp
  assert.equal(a('{"a": [1, 2]}').title, 'JSON: Valid JSON'); assert.equal(a('{"a": 1,}').kind, 'problem'); assert.match(a('{"a": 1,}').title, /^Invalid JSON at line 1/); assert.deepEqual(a('[1]').go, { path: 'data/json', params: { json: '[1]' } });
  assert.equal(a('1.2.3 vs 1.10.0').value, '1.10.0 is newer');
  assert.equal(a('1.5 GB in MiB').value, '1,430.51 MiB'); assert.equal(a('1500 mb to gb').value, '1.5 GB');
  assert.match(a('keycode enter').value, /keyCode 13/);
  assert.equal(a('slug Hello World!').value, 'hello-world'); assert.equal(a('snake case userId').value, 'user_id');
  assert.match(a('password').value, /^\S{16}$/); assert.match(a('pin 6').value, /^\d{6}$/); assert.match(a('uuid').value, /^[0-9a-f-]{36}$/);
  assert.equal(a('is http://hbl-secure-login.xyz/verify safe').title, 'Link check: Dangerous');
  assert.equal(a('how strong is Pakistan@123').value, 'Weak'); assert.equal(a('how strong is Pakistan@123').go.params, null); // a password is never put in the address
  assert.match(a('lorem 2 sentences').value, /^Lorem ipsum dolor sit amet/);
  assert.match(a('eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.x').title, /^JWT/);
  assert.equal(a('http 999'), null); assert.equal(a('port 70000').kind, 'problem');
  for (const q of ['', 'json', 'regex', 'hello world', 'x'.repeat(301)]) assert.equal(a(q), null, q);
  // Every page an answer opens is a real tab, and every value it fills is a field there.
  for (const q of ['base64 hello', 'md5 hi', 'chmod 644', 'http 500', 'port 22', 'mime png', '10.0.0.0/8', '#abc', 'cron 0 0 * * *', '1700000000', 'timestamp 2026-01-01', '1.0.0 vs 2.0.0', '2 GB in MB', 'keycode esc', 'slug A B', 'camel case a b', 'www.example.com', 'lorem 3 words', '{"x":1}']) {
    const { path, params } = a(q).go, [id, tab] = path.split('/'), t = T.tools.find(x => x.id === id).tabs.find(x => x.id === tab), me = facts();
    const ids = Core.sharedInputs(t, app).map(i => i.id).concat(...t.parts.map(p => Core.ownInputs(p, t, app, me).map(i => i.id)));
    for (const k of Object.keys(params || {})) assert.ok(ids.includes(k), `${q}: ${k}`);
  }
});

test('tools are found by what people call them', () => {
  const first = q => Core.search(T.tools, q)[0].path;
  assert.equal(first('jwt'), 'encode/jwt'); assert.equal(first('regex'), 'text/regex'); assert.equal(first('base64'), 'encode/text');
  assert.equal(first('cron'), 'time/explain'); assert.equal(first('subnet'), 'network/subnet'); assert.equal(first('gitignore'), 'project/gitignore');
  assert.equal(first('sha256'), 'hash/text'); assert.equal(first('phishing'), 'privacy/links'); assert.equal(first('privacy policy'), 'legal'); assert.equal(first('terms of service'), 'legal/terms');
  assert.equal(first('qr'), 'encode/qr'); assert.equal(first('yaml'), 'data/yaml'); assert.equal(first('diff'), 'text/diff'); assert.equal(first('uuid'), 'passwords/uuid');
});
