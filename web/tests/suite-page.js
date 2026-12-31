// Opens the real page of a suite (index.html with all its scripts) in jsdom, for the suites' own tests.
'use strict';
const fs = require('fs');
const path = require('path');
const assert = require('node:assert/strict');
const { JSDOM } = require('jsdom');

module.exports = function suitePage(dir) {
  const HTML = fs.readFileSync(path.join(dir, 'index.html'), 'utf8'), id = path.basename(dir), KEY = 'smallapps:suite:' + id;
  const SCRIPTS = [...HTML.matchAll(/<script src="([^"]+)"><\/script>/g)].map(m => fs.readFileSync(path.join(dir, m[1]), 'utf8')).join('\n;\n');
  async function boot(hash, saved) {
    const dom = new JSDOM(HTML.replace(/<script[^>]*><\/script>/g, ''), { url: `http://localhost/web/suites/${id}/index.html` + (hash || ''), runScripts: 'outside-only', pretendToBeVisual: true });
    const w = dom.window;
    w.scrollTo = () => {};
    if (!w.TextEncoder) w.TextEncoder = TextEncoder; // as in every browser; jsdom lacks it (the QR code app reads text as UTF-8)
    w.problems = [];
    w.addEventListener('error', e => w.problems.push(String(e.error || e.message)));
    w.console.error = (...a) => w.problems.push(a.map(String).join(' '));
    // As in a browser (and as tests/apps.test.js gives the single apps): text to bytes and WebCrypto.
    w.TextEncoder = TextEncoder; w.TextDecoder = TextDecoder;
    if (!w.crypto || !w.crypto.getRandomValues || !w.crypto.subtle) Object.defineProperty(w, 'crypto', { value: require('crypto').webcrypto, configurable: true });
    if (saved) w.localStorage.setItem(KEY, typeof saved === 'string' ? saved : JSON.stringify(saved));
    w.eval(SCRIPTS);
    return w;
  }
  const $ = (w, s) => w.document.querySelector(s), $$ = (w, s) => [...w.document.querySelectorAll(s)];
  const wait = ms => new Promise(r => setTimeout(r, ms));
  return {
    HTML, boot, $, $$, wait,
    async goTo(w, hash) { w.location.hash = hash; await wait(20); },
    put(w, input, value) { input.value = value; input.dispatchEvent(new w.Event(input.tagName === 'SELECT' ? 'change' : 'input', { bubbles: true })); },
    labelled(w, text) { const l = $$(w, '.su-label').find(x => x.firstChild.textContent === text && !x.closest('[hidden]')); assert.ok(l, 'no field ' + text); return w.document.getElementById(l.htmlFor) || l.parentNode.querySelector('.su-seg, .su-rows'); },
    card: (w, name) => $$(w, '.su-card').find(c => (c.querySelector('h2') || {}).textContent === name),
    stored: w => JSON.parse(w.localStorage.getItem(KEY) || '{}'),
    key(w, el, k) { el.dispatchEvent(new w.KeyboardEvent('keydown', { key: k, bubbles: true, cancelable: true })); },
    /** Opens every path and checks what must be true of each page: a result, no problem, unique ids, a name for every field. */
    async everyPage(w, paths) {
      for (const p of paths) {
        await this.goTo(w, '#/' + p);
        assert.ok($(w, '.su-main strong, .su-units b, .su-calc-in, .su-go, .su-ringtext strong:not([hidden])'), p);
        assert.equal($$(w, '.su-problem:not([hidden])').map(x => x.textContent).join(), '', p);
        const ids = $$(w, '[id]').map(x => x.id); assert.equal(new Set(ids).size, ids.length, 'ids on ' + p);
        for (const c of $$(w, 'main input, main select, main textarea')) assert.ok(c.getAttribute('aria-label') || (c.labels && c.labels.length), `${p}: a field without a name`);
      }
      assert.deepEqual(w.problems, []);
    }
  };
};
