const test = require('node:test');
const assert = require('node:assert/strict');
const { splitWords, convert, convertAll, spec } = require('./logic.js');
const c = (s, o) => convert(s, o).cases;

test('splits any style into words, acronyms included', () => {
  assert.deepEqual(splitWords('XMLHttpRequest'), ['XML', 'Http', 'Request']);
  assert.deepEqual(splitWords('user_id'), ['user', 'id']);
  assert.deepEqual(splitWords('content-type'), ['content', 'type']);
  assert.deepEqual(splitWords('  first   name '), ['first', 'name']);
  assert.deepEqual(splitWords('base64Encode'), ['base64', 'Encode']);
  assert.deepEqual(splitWords('base64Encode', true), ['base', '64', 'Encode']);
});

test('every case for XMLHttpRequest, worked by hand', () => {
  assert.deepEqual(c('XMLHttpRequest'), { camel: 'xmlHttpRequest', pascal: 'XmlHttpRequest', snake: 'xml_http_request', kebab: 'xml-http-request',
    constant: 'XML_HTTP_REQUEST', dot: 'xml.http.request', train: 'Xml-Http-Request', title: 'Xml Http Request' });
  assert.equal(c('XMLHttpRequest', { keepAcronyms: true }).pascal, 'XMLHttpRequest');
});

test('acronyms, numbers and prefixes as chosen', () => {
  assert.equal(c('parse_http_response').camel, 'parseHttpResponse');
  assert.equal(c('parseHTTPResponse').camel, 'parseHttpResponse');
  assert.equal(c('parseHTTPResponse', { keepAcronyms: true }).camel, 'parseHTTPResponse');
  assert.equal(c('base64Encode').snake, 'base64_encode');
  assert.equal(c('base64Encode', { separateNumbers: true }).snake, 'base_64_encode');
  assert.equal(c('_privateField', { keepPrefix: true }).snake, '_private_field');
  assert.equal(c('_privateField').snake, 'private_field');
  assert.equal(c('content-type').train, 'Content-Type');
  assert.equal(c('naïveCafé').snake, 'naïve_café');
});

test('defaults: seven names to camelCase', () => {
  const d = {}; spec.inputs.forEach(i => { d[i.id] = i.value; });
  const r = spec.compute(d);
  assert.equal(r.text, 'userId\nxmlHttpRequest\nparseHttpResponse\nbase64Encode\ncontentType\n_privateField\nfirstName');
  assert.equal(r.items[1].value, '7');
  assert.equal(r.table.rows[0][3], 'user_id');
  assert.equal(spec.compute({ ...d, to: 'constant' }).text.split('\n')[4], 'CONTENT_TYPE');
});

test('flags results that start with a digit', () => {
  const r = convertAll('2fa token');
  assert.equal(r[0].cases.camel, '2faToken');
  assert.match(r[0].note, /digit/);
});

test('refuses empty or unusable input with friendly messages', () => {
  assert.throws(() => convertAll('  \n  '), /at least one name/);
  assert.throws(() => convertAll('ok\n---'), /Line 2 .* no letters or digits/);
  assert.throws(() => spec.compute({ names: 'a', to: 'shouty' }), /Choose a case/);
});
