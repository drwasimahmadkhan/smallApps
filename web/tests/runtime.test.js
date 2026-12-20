// Runtime privacy, reset and accessibility behaviour in a DOM.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const { JSDOM } = require('jsdom');

const WEB = path.resolve(__dirname, '..');

async function openApp(slug, beforeScripts) {
  const dir = path.join(WEB, 'apps', slug);
  const html = fs.readFileSync(path.join(dir, 'index.html'), 'utf8');
  const dom = new JSDOM(html, { url: `http://localhost/web/apps/${slug}/index.html`, runScripts: 'outside-only', pretendToBeVisual: true });
  const w = dom.window;
  w.TextEncoder = TextEncoder; w.TextDecoder = TextDecoder;
  if (beforeScripts) beforeScripts(w);
  for (const src of ['../../shared/lib.js', 'logic.js', '../../shared/runtime.js']) {
    w.eval(fs.readFileSync(path.resolve(dir, src), 'utf8'));
  }
  await new Promise(r => setTimeout(r, 30));
  return dom;
}

test('JWT app never persists tokens and Reset clears stored values', async () => {
  const sample = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.c2ln';
  const dom = await openApp('jwt-decoder', w => {
    w.localStorage.setItem('smallapps:web:jwt-decoder', JSON.stringify({ token: sample, leeway: '5' }));
  });
  const w = dom.window, d = w.document;
  const stored = () => w.localStorage.getItem('smallapps:web:jwt-decoder');
  assert.ok(!/eyJ|token/.test(stored() || ''), 'old token must be scrubbed on load: ' + stored());

  const leeway = d.getElementById('f_leeway');
  assert.equal(leeway.value, '5', 'non-secret value is restored');
  leeway.value = '10';
  leeway.dispatchEvent(new w.Event('input', { bubbles: true }));
  const afterChange = JSON.parse(stored());
  assert.equal(afterChange.leeway, '10');
  assert.ok(!('token' in afterChange));

  const token = d.getElementById('f_token');
  token.value = 'new.secret.jwt';
  token.dispatchEvent(new w.Event('input', { bubbles: true }));
  assert.ok(!/new\.secret\.jwt|"token"/.test(stored() || ''));

  const reset = [...d.querySelectorAll('button')].find(b => b.textContent === 'Reset');
  reset.click();
  assert.equal(stored(), null, 'Reset removes persisted state');
  assert.equal(d.getElementById('f_leeway').value, '0');
  w.close();
});

test('row labels are associated, and removing a row keeps focus in the table', async () => {
  const dom = await openApp('gpa-calculator');
  const w = dom.window, d = w.document;
  const group = d.querySelector('.sa-rows');
  assert.equal(group.getAttribute('role'), 'group');
  const label = d.getElementById(group.getAttribute('aria-labelledby'));
  assert.ok(label && label.textContent.length > 0);
  assert.equal(label.getAttribute('for'), null);
  const remove = d.querySelector('tbody .sa-icon-btn');
  remove.focus();
  remove.click();
  assert.notEqual(d.activeElement, d.body);
  assert.ok(d.activeElement && (d.activeElement.classList.contains('sa-icon-btn') || d.activeElement.classList.contains('sa-add-row')));
  w.close();
});
