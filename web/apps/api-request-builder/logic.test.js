const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');

const defaults = Object.fromEntries(app.spec.inputs.map(i => [i.id, i.value]));
const base = { method: 'GET', url: 'https://api.example.com/items', params: '', headers: '', token: '', bodyType: 'none', body: '', shell: 'bash', follow: false, include: false };

test('default POST with a JSON body: Content-Type added, no needless -X POST', () => {
  const r = app.spec.compute(defaults);
  assert.equal(r.text, [
    "curl 'https://api.example.com/v1/orders?notify=true' \\",
    "  -H 'Accept: application/json' \\",
    "  -H 'Content-Type: application/json' \\",
    "  --data-raw '{\n  \"item\": \"Chai\",\n  \"qty\": 2\n}'"].join('\n'));
  assert.equal(r.items[0].value, 'POST https://api.example.com/v1/orders?notify=true');
  // {, newline, 17-char item line, newline, 10-char qty line, newline, } = 32 bytes
  assert.equal(r.items[2].value, '32 bytes (json)');
});

test('query parameters are encoded and added to an existing query', () => {
  const r = app.spec.compute({ ...base, url: 'https://x.pk/search?page=2', params: 'q=chai & biscuits\ncity=Lahore' });
  assert.equal(r.text, "curl 'https://x.pk/search?page=2&q=chai%20%26%20biscuits&city=Lahore'");
  assert.equal(app.spec.compute({ ...base, url: 'https://x.pk/a?', params: 'b=1' }).items[0].value, 'GET https://x.pk/a?b=1');
});

test('single quotes are escaped for bash and for PowerShell', () => {
  const b = app.spec.compute({ ...base, method: 'PUT', bodyType: 'text', body: "it's done" });
  assert.equal(b.text, "curl -X PUT 'https://api.example.com/items' \\\n  -H 'Content-Type: text/plain' \\\n  --data-raw 'it'\\''s done'");
  const p = app.spec.compute({ ...base, method: 'PUT', bodyType: 'text', body: "it's done", shell: 'ps' });
  assert.equal(p.text, "curl.exe -X PUT 'https://api.example.com/items' `\n  -H 'Content-Type: text/plain' `\n  --data-raw 'it''s done'");
});

test('form fields, bearer token, HEAD, DELETE and options', () => {
  const f = app.spec.compute({ ...base, method: 'POST', bodyType: 'form', body: 'name=Ali Khan\ncity=Karachi', token: 'abc123', follow: true });
  assert.equal(f.text, "curl -L 'https://api.example.com/items' \\\n  -H 'Authorization: Bearer abc123' \\\n  --data-urlencode 'name=Ali Khan' \\\n  --data-urlencode 'city=Karachi'");
  assert.equal(app.spec.compute({ ...base, method: 'HEAD', include: true }).text, "curl -I 'https://api.example.com/items'");
  assert.equal(app.spec.compute({ ...base, method: 'DELETE' }).text, "curl -X DELETE 'https://api.example.com/items'");
  assert.match(app.spec.compute({ ...base, body: 'x' }).note, /not sent/);
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => app.spec.compute({ ...base, url: 'api.example.com' }), /must start with http/);
  assert.throws(() => app.spec.compute({ ...base, url: 'https://exa mple.com' }), /not valid|contains a space/);
  assert.throws(() => app.spec.compute({ ...base, headers: 'Bad Header: x' }), /not a valid header name/);
  assert.throws(() => app.spec.compute({ ...base, headers: 'NoColon' }), /Name: value/);
  assert.throws(() => app.spec.compute({ ...base, method: 'POST', bodyType: 'json', body: "{'a': 1}" }), /not valid JSON/);
  assert.throws(() => app.spec.compute({ ...base, method: 'HEAD', bodyType: 'text', body: 'x' }), /HEAD request cannot have a body/);
  assert.throws(() => app.spec.compute({ ...base, token: 't', headers: 'Authorization: Basic x' }), /Keep one/);
});

test('PowerShell curly quotes are doubled; form field names are encoded so name@x never reads a file', () => {
  const p = app.spec.compute({ ...base, method: 'POST', bodyType: 'text', body: 'Ali\u2019s order', shell: 'ps' });
  assert.match(p.text, /--data-raw 'Ali\u2019\u2019s order'$/);
  const f = app.spec.compute({ ...base, method: 'POST', bodyType: 'form', body: 'e-mail@work=ali@x.pk\nfull name=Ali' });
  assert.match(f.text, /--data-urlencode 'e-mail%40work=ali@x\.pk'/);
  assert.match(f.text, /--data-urlencode 'full%20name=Ali'$/);
  assert.equal(app.spec.inputs.find(i => i.id === 'token').noSave, true);
});
