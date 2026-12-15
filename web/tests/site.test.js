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
