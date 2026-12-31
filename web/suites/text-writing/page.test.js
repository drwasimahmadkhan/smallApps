// The real page (index.html with all its scripts) in jsdom.
const test = require('node:test');
const assert = require('node:assert/strict');
const page = require('../../tests/suite-page.js')(__dirname);
const { HTML, boot, $, $$, wait, goTo, put, labelled, card, stored, key } = page;
const main = (w, name) => card(w, name).querySelector('.su-main strong').textContent;
const button = (w, re) => $$(w, 'button').find(b => re.test(b.textContent));
const box = w => labelled(w, 'Your text');

test('every tool and tab opens without an error and shows a result', async () => {
  const w = await boot();
  const paths = w.eval("SuiteTools.tools.flatMap(t => t.tabs.map(x => t.id + '/' + x.id)).join()").split(',');
  assert.equal(paths.length, 37);
  await page.everyPage(w, paths);
  w.close();
});

test('each of the 45 apps can be reached from the first page, with its own options', async () => {
  const w = await boot();
  const tools = JSON.parse(w.eval(`JSON.stringify(SuiteTools.tools.map(t => ({ id: t.id, tabs: t.tabs.map(tab => ({ id: tab.id, parts: tab.parts.map(p => ({ app: p.app, name: p.name,
    label: SuiteCore.ownInputs(p, tab, s => SmallApps[s], {}).filter(i => !p.when || !p.when[i.id]).map(i => i.label)[0] })), many: tab.parts.length > 1 || (tab.shared || []).length > 0 })) })))`));
  const seen = new Set();
  for (const t of tools) {
    await goTo(w, '#/');
    assert.ok($(w, `a.su-tile[href="#/${t.id}"]`), t.id); assert.ok($(w, `.su-nav a[href="#/${t.id}"]`), t.id);
    for (const tab of t.tabs) {
      if (t.tabs.length > 1) { await goTo(w, '#/' + t.id); assert.ok($(w, `.su-tabs a[href="#/${t.id}/${tab.id}"]`), tab.id); }
      await goTo(w, `#/${t.id}/${tab.id}`);
      for (const p of tab.parts) {
        if (tab.many) assert.ok(card(w, p.name), `${t.id}/${tab.id}: ${p.name}`);
        if (p.label) assert.ok(labelled(w, p.label), `${p.app}: ${p.label}`);
        seen.add(p.app);
      }
    }
  }
  assert.equal(seen.size, 45);
  assert.deepEqual(w.problems, []);
  w.close();
});

test('the text is typed once: every tool under Your text uses it, and it is kept on this device', async () => {
  const w = await boot();
  assert.match($(w, '.su-banner').textContent, /example text/);
  assert.equal($(w, '.su-glance strong').textContent, '63');                       // the example has 63 words
  button(w, /^Type my own text$/).click(); await wait(20);
  assert.equal(w.location.hash, '#/count/counts'); assert.equal(box(w).value, '');
  assert.match($(w, '.su-problem:not([hidden])').textContent, /Type or paste your text in the box first/);
  put(w, box(w), 'pear\napple\nfig\napple'); await wait(120);
  assert.equal(main(w, 'Words and characters'), '4');
  assert.equal(stored(w).me.text, 'pear\napple\nfig\napple');
  await goTo(w, '#/change/sort'); assert.equal(box(w).value, 'pear\napple\nfig\napple');
  assert.equal(card(w, 'Sorted').querySelector('.su-pre').textContent, 'apple\napple\nfig\npear');
  await goTo(w, '#/change/case'); put(w, labelled(w, 'Convert to'), 'upper'); await wait(120);
  assert.equal(card(w, 'In the new case').querySelector('.su-pre').textContent, 'PEAR\nAPPLE\nFIG\nAPPLE');
  await goTo(w, '#/'); assert.equal($(w, '.su-banner'), null); assert.equal($(w, '.su-glance strong').textContent, '4');
  w.close();
});

test('clearing my text takes two presses', async () => {
  const w = await boot('#/clean/tidy', { me: { text: 'my  own text', name: 'Bilal Ahmed' } });
  button(w, /^Clear what is entered here$/).click(); assert.equal(stored(w).me.text, 'my  own text');
  button(w, /^Press again to clear it$/).click(); await wait(20);
  assert.equal(stored(w).me.text, ''); assert.equal(stored(w).me.name, 'Bilal Ahmed'); // only what this page asks for
  assert.equal(box(w).value, '');
  w.close();
});

test('a changed text is shown first, and can be copied or downloaded on its own', async () => {
  const w = await boot('#/change/number', { me: { text: 'tea\nmilk' } }), made = [];
  w.URL.createObjectURL = blob => { made.push(blob); return 'blob:x'; }; w.URL.revokeObjectURL = () => {};
  const c = card(w, 'Numbered');
  assert.equal(c.querySelector('.su-adjust').open, true); // the only card: its options are open
  assert.deepEqual([...c.querySelector('.su-result').children].slice(0, 2).map(x => x.className), ['su-main', 'su-pre']); // not behind Details
  assert.equal(c.querySelector('.su-pre').textContent, '1. tea\n2. milk');
  button(w, /^Download numbered\.txt$/).click();
  assert.equal(made.length, 1);
  assert.equal(await new Promise(done => { const f = new w.FileReader(); f.onload = () => done(f.result); f.readAsText(made[0]); }), '1. tea\n2. milk');
  await goTo(w, '#/count/counts'); assert.equal(card(w, 'Words and characters').querySelector('.su-adjust').open, false);
  w.close();
});

test('a text file can be opened to check its real line endings, and is not kept', async () => {
  const w = await boot('#/clean/hidden');
  const c = card(w, 'Spaces, tabs and line endings');
  put(w, labelled(w, 'Check'), 'file'); await wait(120);
  assert.match(c.textContent, /Open a text file first/);
  const input = labelled(w, 'Or open a text file');
  Object.defineProperty(input, 'files', { value: [new w.File(['a\tb  \r\nc\r\n'], 'notes.txt', { type: 'text/plain' })] });
  input.dispatchEvent(new w.Event('change', { bubbles: true })); await wait(200);
  assert.match(main(w, 'Spaces, tabs and line endings'), /CRLF/);
  assert.equal(JSON.stringify(stored(w)).includes('a\\tb'), false);
  w.close();
});

test('details typed in one document start the others; one list is used by both draws', async () => {
  const w = await boot('#/documents/cover');
  put(w, labelled(w, 'Your full name'), 'Bilal Ahmed'); await wait(120);
  assert.match($(w, '.su-pre').textContent, /^Bilal Ahmed\n/);
  await goTo(w, '#/documents/resume'); assert.equal(labelled(w, 'Full name').value, 'Bilal Ahmed');
  await goTo(w, '#/documents/letter'); assert.equal(labelled(w, 'Your name').value, 'Bilal Ahmed');
  await goTo(w, '#/draw/pick'); put(w, labelled(w, 'Names (one per line; "Name * 3" for extra entries)'), 'Ali\nSara'); await wait(120);
  assert.match($(w, '.su-empty').textContent, /Press Pick winners/);
  await goTo(w, '#/draw/shuffle'); assert.equal(labelled(w, 'Names or items (one per line)').value, 'Ali\nSara');
  button(w, /^Shuffle$/).click(); await wait(20); assert.equal($(w, '.su-main strong').textContent, '2');
  w.close();
});

test('a question in the search box opens its tool but never changes my text', async () => {
  const w = await boot('', { me: { text: 'my text' } }), s = $(w, '.su-search');
  put(w, s, '1.5 lakh in words'); assert.equal($(w, '.su-answer strong').textContent, 'Rupees One Lakh Fifty Thousand Only');
  key(w, s, 'Enter'); await wait(120);
  assert.equal(w.location.hash, '#/numbers/words'); assert.equal(labelled(w, 'Amount or number').value, '1.5 lakh');
  assert.equal(main(w, 'In Urdu'), 'ایک لاکھ پچاس ہزار روپے');
  put(w, s, 'rot13 hello'); assert.equal($(w, '.su-answer strong').textContent, 'uryyb'); assert.match($(w, '.su-answer').textContent, /Copy/);
  put(w, s, 'resume'); key(w, s, 'Enter'); await wait(20); assert.equal(w.location.hash, '#/documents/resume');
  put(w, s, 'zzzz'); assert.match($(w, '.su-none').textContent, /Nothing found/);
  put(w, s, '<img src=x onerror=alert(1)>'); assert.equal($(w, '.su-found img'), null);
  await goTo(w, '#/count/counts'); assert.equal(box(w).value, 'my text'); assert.equal(stored(w).me.text, 'my text');
  w.close();
});

test('damaged storage does no harm', async () => {
  for (const me of [5, [], { text: 7, list: ['x'], name: { a: 1 } }, { constructor: 'x' }, null]) {
    const w = await boot('#/count/counts', { me }); await goTo(w, '#/change/case'); await goTo(w, '#/'); assert.deepEqual(w.problems, [], JSON.stringify(me)); w.close();
  }
});

test('the page allows no outside code and loads each app once', () => {
  assert.match(HTML, /http-equiv="Content-Security-Policy" content="[^"]*script-src 'self'/);
  const src = [...HTML.matchAll(/<script src="([^"]+)"/g)].map(m => m[1]);
  assert.equal(new Set(src).size, src.length); assert.ok(src.every(s => !/^(https?:)?\/\//.test(s)));
  assert.equal(src.filter(s => s.startsWith('../../apps/')).length, 45);
});
