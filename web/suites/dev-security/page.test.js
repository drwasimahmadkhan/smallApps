// The real page (index.html with all its scripts) in jsdom.
const test = require('node:test');
const assert = require('node:assert/strict');
const page = require('../../tests/suite-page.js')(__dirname);
const { HTML, boot, $, $$, wait, goTo, put, labelled, card, stored, key } = page;
const main = (w, name) => card(w, name).querySelector('.su-main strong').textContent;
const button = (w, re) => $$(w, 'button').find(b => re.test(b.textContent));
const BACKGROUND = ['hash/text']; // worked out with WebCrypto, so the answer comes a moment later
const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==', 'base64');
function open(w, label, file) {
  const input = labelled(w, label);
  Object.defineProperty(input, 'files', { value: [file], configurable: true });
  input.dispatchEvent(new w.Event('change', { bubbles: true }));
}

test('every tool and tab opens without an error and shows a result', async () => {
  const w = await boot();
  const paths = w.eval("SuiteTools.tools.flatMap(t => t.tabs.map(x => t.id + '/' + x.id)).join()").split(',');
  assert.equal(paths.length, 65);
  await page.everyPage(w, paths.filter(p => !BACKGROUND.includes(p)));
  for (const p of BACKGROUND) { await goTo(w, '#/' + p); await wait(150); assert.ok($(w, '.su-result .su-items'), p); } // the hashes are a list, none above the others
  assert.deepEqual(w.problems, []);
  w.close();
});

test('each of the 74 apps can be reached from the first page, with its own options', async () => {
  const w = await boot();
  const tools = JSON.parse(w.eval(`JSON.stringify(SuiteTools.tools.map(t => ({ id: t.id, tabs: t.tabs.map(tab => ({ id: tab.id, parts: tab.parts.map(p => ({ app: p.app, name: p.name,
    labels: SuiteCore.ownInputs(p, tab, s => SmallApps[s], {}).map(i => i.label) })), many: tab.parts.length > 1 || (tab.shared || []).length > 0 })) })))`));
  const seen = new Set();
  for (const t of tools) {
    await goTo(w, '#/');
    assert.ok($(w, `a.su-tile[href="#/${t.id}"]`), t.id); assert.ok($(w, `.su-nav a[href="#/${t.id}"]`), t.id);
    for (const tab of t.tabs) {
      if (t.tabs.length > 1) { await goTo(w, '#/' + t.id); assert.ok($(w, `.su-tabs a[href="#/${t.id}/${tab.id}"]`), tab.id); }
      await goTo(w, `#/${t.id}/${tab.id}`);
      for (const p of tab.parts) {
        if (tab.many) assert.ok(card(w, p.name), `${t.id}/${tab.id}: ${p.name}`);
        for (const l of p.labels) assert.ok(labelled(w, l), `${p.app}: ${l}`); // every option of the app is on the page
        seen.add(p.app);
      }
    }
  }
  assert.equal(seen.size, 74);
  assert.deepEqual(w.problems, []);
  w.close();
});

test('one box feeds every card on its tab, and code is shown first and can be downloaded', async () => {
  const w = await boot('#/encode/text');
  put(w, labelled(w, 'Text or code to encode or decode'), 'hello'); await wait(150);
  assert.equal(card(w, 'Base64').querySelector('.su-pre').textContent, 'aGVsbG8=');
  put(w, labelled(w, 'Text or code to encode or decode'), 'a b&c'); await wait(150);
  assert.equal(card(w, 'URL encoding').querySelector('.su-pre').textContent, 'a%20b%26c');
  assert.equal(card(w, 'HTML entities').querySelector('.su-pre').textContent, 'a b&amp;c');
  put(w, labelled(w, 'Text or code to encode or decode'), ''); await wait(150);
  assert.match($(w, '.su-problem:not([hidden])').textContent, /^Type or paste text or code/);
  await goTo(w, '#/data/json');
  put(w, labelled(w, 'JSON'), '{"b":1,'); await wait(150);
  assert.match(card(w, 'Formatted').querySelector('.su-problem').textContent, /\S/); // the app's own message about the broken JSON
  put(w, labelled(w, 'JSON'), '{"b":1}'); await wait(150);
  assert.equal(card(w, 'Formatted').querySelector('.su-pre').textContent, '{\n  "b": 1\n}');
  assert.ok(button(w, /^Download /));
  assert.ok($(w, '#app.su-mono')); // code in a fixed-width font
  w.close();
});

test('hashes and encryption are worked out in the background and shown when ready', async () => {
  const w = await boot('#/hash/text');
  put(w, labelled(w, 'Text'), 'abc'); await wait(250);
  assert.match($(w, '.su-result').textContent, /ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad/);
  await goTo(w, '#/passwords/encrypt');
  assert.match($(w, '.su-result').textContent, /Press Encrypt \/ decrypt/);
  put(w, labelled(w, 'Text'), 'Gate 2 at 5'); put(w, labelled(w, 'Password'), 'river-lamp');
  button(w, /^Encrypt \/ decrypt$/).click(); await wait(400);
  const sealed = $(w, '.su-pre').textContent;
  assert.notEqual(sealed, 'Gate 2 at 5');
  put(w, labelled(w, 'What to do'), 'decrypt'); put(w, labelled(w, 'Text'), sealed);
  button(w, /^Encrypt \/ decrypt$/).click(); await wait(400);
  assert.equal($(w, '.su-pre').textContent, 'Gate 2 at 5');
  assert.equal(JSON.stringify(stored(w)).includes('river-lamp'), false); // secrets are never kept
  assert.deepEqual(w.problems, []);
  w.close();
});

test('a password typed to check it is not kept on the device', async () => {
  const w = await boot('#/passwords/check');
  put(w, labelled(w, 'Password to check'), 'my-Secret-9'); await wait(150);
  assert.match(main(w, 'How strong it is'), /\S/);
  put(w, labelled(w, 'Password to check'), ''); await wait(150);
  assert.match($(w, '.su-problem:not([hidden])').textContent, /Type or paste a password/);
  put(w, labelled(w, 'Password to check'), 'my-Secret-9'); await wait(150);
  assert.equal(JSON.stringify(stored(w)).includes('my-Secret-9'), false);
  w.close();
});

test('an image file is read as bytes and becomes a data URI', async () => {
  const w = await boot('#/encode/image');
  open(w, 'Image file', new w.File([PNG], 'dot.png', { type: 'image/png' })); await wait(200);
  assert.match($(w, '.su-pre').textContent, /^data:image\/png;base64,iVBORw0KGgo/);
  assert.equal(JSON.stringify(stored(w)).includes('iVBOR'), false);
  w.close();
});

test('a QR code picture is decoded and read; a browser that cannot read pictures says so', async () => {
  const w = await boot('#/encode/qr');
  assert.match($(w, '.su-result').textContent, /Choose a photo/);
  open(w, 'Photo or screenshot of a QR code', new w.File([PNG], 'code.png', { type: 'image/png' })); await wait(200);
  assert.match($(w, '.su-result').textContent, /cannot read images/); // jsdom draws no pictures
  // With the picture decoded into pixels, as a real browser does, the reader's own compute reads it.
  const q = require('../../apps/qr-code-generator/logic.js').makeQR('WIFI test', 'M'), n = q.size, s = 3, W = (n + 8) * s, data = new Uint8ClampedArray(W * W * 4).fill(255);
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) if (q.modules[y][x]) for (let dy = 0; dy < s; dy++) for (let dx = 0; dx < s; dx++) { const i = (((y + 4) * s + dy) * W + (x + 4) * s + dx) * 4; data[i] = data[i + 1] = data[i + 2] = 0; }
  w.SuiteTools.pictures.read = bytes => (bytes.length ? Promise.resolve({ width: W, height: W, data, name: 'image', type: '', size: bytes.length }) : Promise.reject(new Error('no bytes')));
  open(w, 'Photo or screenshot of a QR code', new w.File([PNG], 'code2.png', { type: 'image/png' })); await wait(200);
  assert.match($(w, '.su-result').textContent, /WIFI test/);
  put(w, labelled(w, 'Show'), 'details'); await wait(200); // a changed option reads the same picture again
  assert.match($(w, '.su-result').textContent, /WIFI test/);
  assert.equal(JSON.stringify(stored(w)).includes('WIFI'), false);
  assert.deepEqual(w.problems, []);
  w.close();
});

test('a key pressed in the Key codes box is recorded, not typed', async () => {
  const w = await boot('#/reference/keys');
  const box = labelled(w, 'Click here, then press any key');
  const e = new w.KeyboardEvent('keydown', { key: 'Enter', code: 'NumpadEnter', bubbles: true, cancelable: true });
  box.dispatchEvent(e); await wait(150);
  assert.equal(e.defaultPrevented, true); assert.equal(box.value, '');
  assert.match($(w, '.su-result').textContent, /NumpadEnter/);
  const tab = new w.KeyboardEvent('keydown', { key: 'Tab', code: 'Tab', bubbles: true, cancelable: true });
  box.dispatchEvent(tab); assert.equal(tab.defaultPrevented, false); // Tab still moves on
  w.close();
});

test('the site details typed once start the privacy policy and the terms', async () => {
  const w = await boot('#/legal/privacy');
  put(w, labelled(w, 'Business or site name'), 'Chai Point'); put(w, labelled(w, 'Website address'), 'https://chaipoint.pk'); await wait(150);
  assert.match($(w, '.su-pre').textContent, /Chai Point/);
  await goTo(w, '#/legal/terms');
  assert.equal(labelled(w, 'Business or site name').value, 'Chai Point');
  assert.equal(labelled(w, 'Privacy policy link (optional)').value, 'https://chaipoint.pk/privacy');
  assert.match($(w, '.su-pre').textContent, /Chai Point/);
  assert.equal(stored(w).me.name, 'Chai Point');
  w.close();
});

test('a colour is shown as a swatch and picked with the colour picker', async () => {
  const w = await boot('#/css/colour');
  assert.equal(labelled(w, 'Pick a colour').type, 'color');
  put(w, labelled(w, 'Or type a colour (overrides the picker)'), 'rgb(255, 136, 0)'); await wait(150);
  assert.equal($(w, '.su-main strong').textContent, '#ff8800');
  assert.equal($(w, '.su-swatch').getAttribute('aria-label'), 'Colour preview #ff8800');
  w.close();
});

test('the search box answers, opens the tool with the value filled in, and never shows HTML', async () => {
  const w = await boot(), s = $(w, '.su-search');
  put(w, s, 'base64 hello'); assert.equal($(w, '.su-answer strong').textContent, 'aGVsbG8=');
  key(w, s, 'Enter'); await wait(150);
  assert.equal(w.location.hash, '#/encode/text'); assert.equal(labelled(w, 'Text or code to encode or decode').value, 'hello');
  put(w, s, 'chmod 640'); assert.equal($(w, '.su-answer strong').textContent, 'rw-r-----');
  key(w, s, 'Enter'); await wait(150); assert.equal(labelled(w, 'Permissions (octal like 755, or symbolic like rwxr-xr-x)').value, '640');
  put(w, s, 'password'); assert.match($(w, '.su-answer').textContent, /Copy/);
  put(w, s, 'how strong is Secret#1'); key(w, s, 'Enter'); await wait(150);
  assert.equal(w.location.hash, '#/passwords/check'); assert.notEqual(labelled(w, 'Password to check').value, 'Secret#1');
  put(w, s, 'jwt'); key(w, s, 'Enter'); await wait(20); assert.equal(w.location.hash, '#/encode/jwt');
  put(w, s, 'zzzz'); assert.match($(w, '.su-none').textContent, /Nothing found/);
  put(w, s, '<img src=x onerror=alert(1)>'); assert.equal($(w, '.su-found img'), null);
  w.close();
});

test('damaged storage does no harm', async () => {
  for (const me of [5, [], { name: 7, site: ['x'], email: { a: 1 } }, { constructor: 'x' }, null]) {
    const w = await boot('#/legal/terms', { me, 'v:data/json': { shared: { json: 5 } } }); await goTo(w, '#/data/json'); await goTo(w, '#/'); assert.deepEqual(w.problems, [], JSON.stringify(me)); w.close();
  }
});

test('the page allows no outside code and loads each app once', () => {
  assert.match(HTML, /http-equiv="Content-Security-Policy" content="[^"]*script-src 'self'/);
  const src = [...HTML.matchAll(/<script src="([^"]+)"/g)].map(m => m[1]);
  assert.equal(new Set(src).size, src.length); assert.ok(src.every(s => !/^(https?:)?\/\//.test(s)));
  assert.equal(src.filter(s => s.startsWith('../../apps/')).length, 74);
});
