// Smoke test of the showcase home page (index.html + site/app.js) in jsdom.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const { JSDOM } = require('jsdom');

const ROOT = path.resolve(__dirname, '..', '..');
const catalog = JSON.parse(fs.readFileSync(path.join(ROOT, 'catalog', 'ideas.json'), 'utf8'));

async function load(hash) {
  const html = fs.readFileSync(path.join(ROOT, 'index.html'), 'utf8').replace(/<script src="site\/app.js"><\/script>/, '');
  const dom = new JSDOM(html, { url: 'http://localhost/' + (hash || ''), runScripts: 'outside-only' });
  const w = dom.window;
  w.fetch = () => Promise.resolve({ ok: true, json: () => Promise.resolve(JSON.parse(JSON.stringify(catalog))) });
  w.eval(fs.readFileSync(path.join(ROOT, 'site', 'app.js'), 'utf8'));
  await new Promise(r => setTimeout(r, 20));
  return w;
}

test('shows stats and built apps by default', async () => {
  const w = await load();
  const d = w.document;
  assert.match(d.getElementById('stats').textContent, /1000curated app ideas/);
  const cards = d.querySelectorAll('.card');
  assert.equal(cards.length, Math.min(60, catalog.summary.built));
  assert.ok([...cards].every(c => c.textContent.includes('Built')));
});

test('search and platform filter', async () => {
  const w = await load('#all/all/all');
  const d = w.document;
  assert.equal(d.getElementById('count').textContent, '1000 apps');
  const q = d.getElementById('q');
  q.value = 'zakat'; q.dispatchEvent(new w.Event('input'));
  await new Promise(r => setTimeout(r, 200));
  const names = [...d.querySelectorAll('.card h3')].map(h => h.textContent);
  assert.ok(names.length >= 2 && names.every(n => /zakat/i.test(n)), names.join(','));
  d.querySelector('.tab:nth-child(4)').click(); // Android
  assert.ok([...d.querySelectorAll('.card .badge')].filter(b => /p-/.test(b.className)).every(b => b.textContent === 'Android'));
});

test('built web apps link to a page that exists', async () => {
  const w = await load('#web/all/built');
  for (const a of w.document.querySelectorAll('.card a.primary')) {
    const href = a.getAttribute('href');
    assert.ok(fs.existsSync(path.join(ROOT, href, 'index.html')), href);
  }
});

test('malformed hash percent-encoding is ignored without breaking the page', async () => {
  const w = await load('#%E0%A4%A');
  const d = w.document;
  assert.match(d.getElementById('stats').textContent, /1000curated app ideas/);
  assert.ok(d.getElementById('count').textContent.includes('apps'));
});

test('tabs expose ARIA tab semantics, keyboard navigation and live count', async () => {
  const w = await load();
  const d = w.document;
  const count = d.getElementById('count');
  assert.equal(count.getAttribute('role'), 'status');
  assert.equal(count.getAttribute('aria-live'), 'polite');
  const grid = d.getElementById('grid');
  assert.equal(grid.getAttribute('role'), 'tabpanel');
  const tabs = [...d.querySelectorAll('[role="tab"]')];
  assert.equal(tabs.length, 4);
  assert.ok(tabs.every(t => t.getAttribute('aria-controls') === 'grid'));
  assert.equal(d.querySelector('[role="tab"][aria-selected="true"]').tabIndex, 0);
  assert.ok(tabs.filter(t => t.getAttribute('aria-selected') === 'false').every(t => t.tabIndex === -1));
  const first = tabs[0];
  first.focus();
  first.dispatchEvent(new w.KeyboardEvent('keydown', { key: 'ArrowRight', bubbles: true }));
  const windowsTab = d.getElementById('tab-windows');
  assert.equal(windowsTab.getAttribute('aria-selected'), 'true');
  assert.equal(windowsTab.tabIndex, 0);
  assert.equal(d.activeElement, windowsTab);
  assert.equal(grid.getAttribute('aria-labelledby'), 'tab-windows');
});

test('home page sets a restrictive CSP and referrer policy', () => {
  const html = fs.readFileSync(path.join(ROOT, 'index.html'), 'utf8');
  assert.match(html, /http-equiv="Content-Security-Policy" content="[^"]*default-src 'self'/);
  assert.match(html, /name="referrer" content="no-referrer"/);
});

test('the suites on the home page exist, and say truthfully how many apps and tools they hold', () => {
  const doc = new JSDOM(fs.readFileSync(path.join(ROOT, 'index.html'), 'utf8')).window.document;
  const cards = [...doc.querySelectorAll('a.suite')];
  const built = fs.readdirSync(path.join(ROOT, 'web', 'suites'));
  assert.deepEqual(cards.map(a => a.getAttribute('href').split('/')[2]).sort(), built.sort());
  for (const a of cards) {
    const file = path.join(ROOT, a.getAttribute('href'));
    assert.ok(fs.existsSync(file), file);
    const { tools, meta } = require(path.join(path.dirname(file), 'tools.js'));
    const { appsOf } = require('../shared/suite-core.js');
    assert.equal(a.querySelector('h3').textContent, meta.name);
    assert.match(a.textContent, new RegExp(`\\b${appsOf(tools).length} [a-z ]+ in ${tools.length} tools\\b`), a.textContent);
  }
});

test('the website is published with everything its pages load', () => {
  const yml = fs.readFileSync(path.join(ROOT, '.github', 'workflows', 'pages.yml'), 'utf8');
  for (const dir of ['web/apps', 'web/suites', 'web/shared']) assert.ok(yml.includes(dir), dir);
});
