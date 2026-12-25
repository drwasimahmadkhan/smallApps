// Contract + smoke tests run for EVERY web app:
//  1. logic.js loads in Node, meta matches the catalog, spec is well formed.
//  2. compute() with default inputs succeeds (the app works out of the box).
//  3. index.html renders in a DOM (jsdom) with a result and no error.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const { JSDOM, VirtualConsole } = require('jsdom');

const WEB = path.resolve(__dirname, '..');
const catalog = JSON.parse(fs.readFileSync(path.join(WEB, '..', 'catalog', 'ideas.json'), 'utf8'));
const ideas = new Map(catalog.ideas.filter(i => i.platform === 'web').map(i => [i.slug, i]));
const appsDir = path.join(WEB, 'apps');
const slugs = fs.readdirSync(appsDir).filter(s => fs.statSync(path.join(appsDir, s)).isDirectory()).sort();

function defaults(spec) {
  const v = {};
  for (const inp of spec.inputs) {
    const d = typeof inp.value === 'function' ? inp.value() : inp.value;
    v[inp.id] = d === undefined ? (inp.type === 'checkbox' ? false : inp.type === 'rows' ? [] : '') : JSON.parse(JSON.stringify(d));
  }
  return v;
}

const TYPES = new Set(['number', 'text', 'textarea', 'select', 'date', 'time', 'checkbox', 'color', 'rows', 'file', 'datetime-local', 'image', 'draw', 'audio', 'video', 'record']);

for (const slug of slugs) {
  test(`${slug}: contract`, async () => {
    const mod = require(path.join(appsDir, slug, 'logic.js'));
    const idea = ideas.get(slug);
    assert.ok(idea, 'app is in the catalog');
    assert.equal(mod.meta.slug, slug);
    assert.equal(mod.meta.name, idea.name);
    assert.equal(mod.meta.tagline, idea.tagline);
    assert.ok(Array.isArray(mod.spec.inputs) && mod.spec.inputs.length > 0, 'has inputs');
    assert.equal(typeof mod.spec.compute, 'function');
    const ids = mod.spec.inputs.map(i => i.id);
    assert.equal(new Set(ids).size, ids.length, 'input ids are unique');
    for (const inp of mod.spec.inputs) {
      assert.ok(inp.label, `${inp.id} has a label`);
      assert.ok(TYPES.has(inp.type || 'text'), `${inp.id} has a known type`);
      if (inp.type === 'select') assert.ok(inp.options && inp.options.length, `${inp.id} has options`);
      if (inp.type === 'rows') assert.ok(inp.columns && inp.columns.length, `${inp.id} has columns`);
    }
    const r = await mod.spec.compute(defaults(mod.spec));
    assert.ok(r && typeof r === 'object', 'compute returns a result for defaults');
    assert.ok(r.items || r.text !== undefined || r.table || r.bars, 'result has content');
  });

  test(`${slug}: renders in the browser`, async () => {
    const html = fs.readFileSync(path.join(appsDir, slug, 'index.html'), 'utf8');
    const errors = [];
    const vc = new VirtualConsole();
    vc.on('jsdomError', e => errors.push(String(e && e.message)));
    vc.on('error', e => errors.push(String(e)));
    const dom = new JSDOM(html, {
      url: `http://localhost/web/apps/${slug}/index.html`,
      runScripts: 'outside-only', virtualConsole: vc, pretendToBeVisual: true
    });
    const { window } = dom;
    // jsdom lacks some APIs every modern browser has.
    window.TextEncoder = TextEncoder; window.TextDecoder = TextDecoder;
    if (!window.crypto || !window.crypto.getRandomValues || !window.crypto.subtle) Object.defineProperty(window, 'crypto', { value: require('crypto').webcrypto, configurable: true });
    if (html.includes('data-custom')) {
      // Custom apps ship their own script list; load it in order.
      const scripts = [...window.document.querySelectorAll('script[src]')].map(s => s.getAttribute('src'));
      for (const src of scripts) window.eval(fs.readFileSync(path.resolve(appsDir, slug, src), 'utf8'));
    } else {
      for (const src of ['../../shared/lib.js', 'logic.js', '../../shared/runtime.js']) {
        window.eval(fs.readFileSync(path.resolve(appsDir, slug, src), 'utf8'));
      }
    }
    await new Promise(r => setTimeout(r, 30));
    for (let i = 0; i < 40 && window.document.querySelector('.sa-results[aria-busy]'); i++) await new Promise(r => setTimeout(r, 25));
    const doc = window.document;
    assert.deepEqual(errors, []);
    const h1 = doc.querySelector('h1');
    assert.ok(h1, 'has a heading');
    assert.equal(h1.textContent, ideas.get(slug).name);
    if (!html.includes('data-custom')) {
      assert.equal(doc.querySelector('.sa-error'), null, 'no error shown for defaults: ' + (doc.querySelector('.sa-error') || {}).textContent);
      assert.ok(doc.querySelector('.sa-results').textContent.trim().length > 0, 'shows a result');
    }
    window.close();
  });
}

test('catalog lists every built web app', () => {
  for (const slug of slugs) assert.equal(ideas.get(slug).status, 'built', `${slug} marked built in ideas.json`);
});

test('every generated web app sets CSP and referrer policy', () => {
  for (const slug of slugs) {
    const html = fs.readFileSync(path.join(appsDir, slug, 'index.html'), 'utf8');
    assert.match(html, /http-equiv="Content-Security-Policy" content="[^"]*default-src 'self'/, slug);
    // Image, audio and video inputs preview the chosen file through a blob: URL.
    assert.match(html, /img-src 'self' data: blob:;[^"]*media-src 'self' blob:/, slug);
    assert.match(html, /name="referrer" content="no-referrer"/, slug);
  }
});
