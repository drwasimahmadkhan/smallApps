// Tests of showing apps inside a suite page with the shared runtime (SmallEmbed.mount in shared/runtime.js).
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const { JSDOM } = require('jsdom');

const SHARED = path.resolve(__dirname, '..', 'shared');
const LIB = fs.readFileSync(path.join(SHARED, 'lib.js'), 'utf8');
const RUNTIME = fs.readFileSync(path.join(SHARED, 'runtime.js'), 'utf8');
const wait = ms => new Promise(r => setTimeout(r, ms));
const echo = { meta: { slug: 'echo', name: 'Echo' }, spec: { inputs: [
  { id: 'pic', label: 'Picture', type: 'text', value: 'none' }, { id: 'word', label: 'Word', type: 'text', value: 'hi' }],
compute: v => ({ items: [{ label: 'Echo', value: v.pic + ' ' + v.word }] }) } };

function suitePage() {
  const w = new JSDOM('<!doctype html><div id="app">the suite</div><div id="a"></div><div id="b"></div>', { url: 'http://localhost/web/suites/x/index.html', runScripts: 'outside-only' }).window;
  w.eval(LIB); w.SmallApps = {}; w.eval(RUNTIME);
  return w;
}

test('on a suite page the runtime shows nothing by itself', () => {
  const w = suitePage();
  assert.equal(w.document.getElementById('app').textContent, 'the suite');
  assert.equal(w.SmallRuntime, undefined);
  assert.equal(typeof w.SmallEmbed.mount, 'function'); assert.equal(typeof w.SmallEmbed.decodeImage, 'function');
});

test('two apps on one page: their own ids, their own storage, no page header, and an input given by the page', async () => {
  const w = suitePage(), d = w.document;
  const a = w.SmallEmbed.mount(echo, d.getElementById('a'), { key: 'k:a', prefix: 'a-', embedded: true, given: { pic: 'cat.png' } });
  w.SmallEmbed.mount(echo, d.getElementById('b'), { key: 'k:b', prefix: 'b-', embedded: true });
  const ids = [...d.querySelectorAll('[id]')].map(x => x.id);
  assert.equal(new Set(ids).size, ids.length);
  assert.ok(ids.includes('f_a-word') && ids.includes('f_b-word') && ids.includes('f_b-pic'));
  assert.equal(d.querySelector('#a #f_a-pic'), null); // given: not shown
  assert.equal(d.querySelector('.sa-header, .sa-hero, .sa-footer'), null);
  assert.equal(d.querySelector('#a .sa-item dd').textContent, 'cat.png hi');
  const word = d.getElementById('f_a-word'); word.value = 'there'; word.dispatchEvent(new w.Event('input'));
  await wait(150);
  assert.equal(d.querySelector('#a .sa-item dd').textContent, 'cat.png there');
  assert.deepEqual(JSON.parse(w.localStorage.getItem('k:a')), { word: 'there' }); // the given input is not kept
  assert.equal(w.localStorage.getItem('k:b'), null);
  a.give('pic', 'dog.png');
  assert.equal(d.querySelector('#a .sa-item dd').textContent, 'dog.png there');
  a.give('word', 'ignored'); // only a given input can be given
  assert.equal(a.getValues().word, 'there');
  a.reset();
  assert.equal(d.querySelector('#a .sa-item dd').textContent, 'dog.png hi'); // a reset keeps what the page gives
  assert.equal(d.querySelector('#b .sa-item dd').textContent, 'none hi');
});

test("a single app's page still finds window.SmallRuntime while its first result is worked out", () => {
  const w = new JSDOM('<!doctype html><div id="app"></div>', { url: 'http://localhost/web/apps/fake/index.html', runScripts: 'outside-only' }).window;
  w.eval(LIB);
  let seen = null;
  w.SmallApp = { meta: { slug: 'fake', name: 'Fake' }, spec: { inputs: [], compute: () => { seen = !!w.SmallRuntime; return { items: [{ label: 'A', value: '1' }] }; } } };
  w.eval(RUNTIME);
  assert.equal(seen, true);
  assert.equal(w.document.title, 'Fake · smallApps');
  assert.ok(w.document.querySelector('.sa-header'));
});
