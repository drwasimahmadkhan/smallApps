// The real page (index.html with all its scripts) in jsdom.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const page = require('../../tests/suite-page.js')(__dirname);
const { boot, $, $$, wait, goTo, put } = page;
const app = slug => require('../../apps/' + slug + '/logic.js');
const KEY = 'smallapps:suite:design-media:';
/** The app's field with this label on the page now. */
const field = (w, text) => { const l = $$(w, '.ds-app .sa-label').find(x => x.textContent === text); assert.ok(l, 'no field ' + text); return w.document.getElementById(l.htmlFor); };
const result = w => $(w, '.ds-app .sa-results').textContent;
const item = (w, label) => { const i = $$(w, '.ds-app .sa-item').find(x => x.querySelector('dt').textContent === label); assert.ok(i, 'no ' + label + ' in ' + result(w)); return i.querySelector('dd').textContent; };
/** jsdom cannot decode pictures; this stands in for the browser: a w × h picture, all grey. */
function pictures(w, wide, high) {
  w.SmallEmbed.decodeImage = f => (/\.bad$/.test(f.name) ? Promise.reject(Object.assign(new Error('This file is not an image this browser can open.'), { name: 'InputError' }))
    : Promise.resolve({ width: wide, height: high, data: new w.Uint8ClampedArray(wide * high * 4).fill(128), name: f.name, type: f.type, size: f.size }));
}
/** The page opened again, as after a reload, with these items in its storage. */
async function reopen(hash, storage) {
  const { JSDOM } = require('jsdom');
  const code = [...page.HTML.matchAll(/<script src="([^"]+)"><\/script>/g)].map(m => fs.readFileSync(path.join(__dirname, m[1]), 'utf8')).join('\n;\n');
  const w = new JSDOM(page.HTML.replace(/<script[^>]*><\/script>/g, ''), { url: 'http://localhost/web/suites/design-media/index.html' + hash, runScripts: 'outside-only', pretendToBeVisual: true }).window;
  w.scrollTo = () => {};
  Object.keys(storage).forEach(k => w.localStorage.setItem(k, storage[k]));
  w.eval(code);
  return w;
}
const file = (w, name, bytes) => new w.File([new Uint8Array(bytes || [1, 2, 3, 4])], name, { type: 'image/png' });

test('every tool and tab opens without an error and shows a result', async () => {
  const w = await boot();
  const paths = w.eval("SuiteTools.tools.flatMap(t => t.tabs.map(x => t.id + '/' + x.id)).join()").split(',');
  assert.equal(paths.length, 35);
  for (const p of paths) {
    await goTo(w, '#/' + p);
    assert.ok($(w, '.ds-app .sa-item, .ds-app .sa-figure, .ds-app .sa-pre'), p);
    assert.equal($$(w, '.sa-error, .su-problem:not([hidden])').map(x => x.textContent).join(), '', p);
    const ids = $$(w, '[id]').map(x => x.id); assert.equal(new Set(ids).size, ids.length, 'ids on ' + p);
    for (const c of $$(w, 'main input, main select, main textarea')) assert.ok(c.getAttribute('aria-label') || (c.labels && c.labels.length), `${p}: a field without a name`);
  }
  assert.deepEqual(w.problems, []);
  w.close();
});

test('each of the 35 apps can be reached from the first page, with every one of its options', async () => {
  const w = await boot();
  const tools = JSON.parse(w.eval('JSON.stringify(SuiteTools.tools.map(t => ({ id: t.id, tabs: t.tabs.map(x => ({ id: x.id, picture: x.picture || null, app: x.parts[0].app })) })))'));
  const seen = new Set();
  for (const t of tools) {
    await goTo(w, '#/');
    assert.ok($(w, `a.su-tile[href="#/${t.id}"]`), t.id); assert.ok($(w, `.su-nav a[href="#/${t.id}"]`), t.id);
    await goTo(w, '#/' + t.id);
    for (const x of t.tabs) {
      if (t.tabs.length > 1) assert.ok($(w, `.su-tabs a[href="#/${t.id}/${x.id}"]`), x.id);
      await goTo(w, `#/${t.id}/${x.id}`);
      assert.equal($(w, '.ds-apphead h2').textContent, app(x.app).meta.name);
      const own = $(w, '.ds-apphead a').getAttribute('href');
      assert.equal(own, `../../apps/${x.app}/index.html`); assert.ok(fs.existsSync(path.join(__dirname, own)), own);
      const labels = $$(w, '.ds-app .sa-label').map(l => l.textContent);
      for (const i of app(x.app).spec.inputs) {
        if (i.id === x.picture) assert.ok(!labels.includes(i.label) && $(w, '.ds-picture'), `${x.app}: ${i.id} comes from Your picture`);
        else assert.ok(labels.includes(i.label), `${x.app}: ${i.label}`);
      }
      seen.add(x.app);
    }
  }
  assert.equal(seen.size, 35);
  assert.deepEqual(w.problems, []);
  w.close();
});

test('the picture is chosen once, and every photo tool uses it', async () => {
  const w = await boot();
  pictures(w, 4, 2);
  w.Suite.picture.choose(file(w, 'cat.png')); await wait(60);
  assert.match($(w, '.ds-picstatus').textContent, /^cat\.png · 4 × 2 pixels · 4 bytes\. Every photo tool here uses it/);
  await goTo(w, '#/resize/resize');
  assert.equal(item(w, 'Original size'), '4 × 2 pixels, 4 bytes');
  assert.equal($(w, '.ds-app .sa-field-image'), null); // no picker of its own
  put(w, field(w, 'Resize by'), 'percent'); put(w, field(w, 'Percentage'), '50'); await wait(200);
  assert.equal(item(w, 'New size'), '2 × 1 pixels');                                 // 4 × 50% = 2, 2 × 50% = 1
  await goTo(w, '#/crop/crop');
  assert.equal(item(w, 'Cropped size'), '2 × 2 pixels');                             // the largest 1:1 square in 4 × 2
  await goTo(w, '#/words/watermark');
  assert.equal(item(w, 'Watermark'), '“© My Shop 2026”');
  await goTo(w, '#/exif/view');                                                      // the same file, read for its EXIF
  assert.match(result(w), /not a JPEG, PNG, WebP or TIFF image/);
  // a new picture reaches the pages already made
  w.Suite.picture.choose(file(w, 'dog.png', [9, 9])); await wait(60);
  await goTo(w, '#/resize/resize'); await wait(150);
  assert.match(item(w, 'Original size'), /^4 × 2 pixels, 2 bytes$/);
  assert.match($(w, '.ds-picstatus').textContent, /^dog\.png/);
  // and none: the tools say what to do
  $$(w, '.ds-picture button').find(b => b.textContent === 'Use no picture').click(); await wait(150);
  assert.equal(item(w, 'Image'), 'Choose a photo above to resize it');
  assert.equal($(w, '.ds-picstatus').textContent, 'Choose it once: every photo tool here uses it. It stays on this page; it is not uploaded or kept.');
  assert.deepEqual(w.problems, []);
  w.close();
});

test('a file that is not a picture, or is too large, is explained in the picture box', async () => {
  const w = await boot('#/resize/resize');
  pictures(w, 4, 2);
  w.Suite.picture.choose(file(w, 'notes.bad')); await wait(60);
  const status = $(w, '.ds-picstatus');
  assert.equal(status.textContent, 'This file is not an image this browser can open.'); assert.ok(status.classList.contains('su-problem'));
  assert.equal(item(w, 'Image'), 'Choose a photo above to resize it');
  await goTo(w, '#/exif/remove'); // its bytes can still be read for their EXIF
  assert.match($(w, '.ds-picstatus').textContent, /^notes\.bad · 4 bytes\. It cannot be shown here, but its details can still be read\.$/);
  const big = file(w, 'huge.png'); Object.defineProperty(big, 'size', { value: 70 * 1024 * 1024 });
  w.Suite.picture.choose(big); await wait(60);
  assert.match($(w, '.ds-picstatus').textContent, /^This file is 70\.00 MB\. The limit is 60\.00 MB\.$/);
  assert.deepEqual(w.problems, []);
  w.close();
});

test('an answer in the search box opens its tool with the values filled in, as the single app works it out', async () => {
  const w = await boot();
  const search = $(w, '.su-search');
  put(w, search, '#777 on white');
  assert.equal($(w, '.su-answer strong').textContent, '4.47 : 1');
  page.key(w, search, 'Enter'); await wait(60);
  assert.equal(w.location.hash, '#/colour/contrast');
  assert.equal(field(w, 'Text colour').value, '#777777'); assert.equal(field(w, 'Background colour').value, '#ffffff');
  const own = app('contrast-checker').spec.compute({ fg: '#777777', bg: '#ffffff', size: 'normal' }).items;
  assert.deepEqual($$(w, '.ds-app .sa-item').map(i => [i.querySelector('dt').textContent, i.querySelector('dd').textContent]), own.map(i => [i.label, String(i.value)]));
  put(w, search, 'instagram story size'); page.key(w, search, 'Enter'); await wait(60);
  assert.equal(w.location.hash, '#/crop/social');
  assert.equal(field(w, 'Fit my image to').value, 'ig-story'); assert.match(result(w), /1080 × 1920 px/);
  put(w, search, 'gif');
  assert.equal($(w, '.su-hit b').textContent, 'Video to GIF');
  assert.deepEqual(w.problems, []);
  w.close();
});

test('settings are kept on this device for each app, apart from its own page, and a tab keeps its work while away', async () => {
  let w = await boot('#/colour/palette');
  put(w, field(w, 'Palette type'), 'mono'); await wait(200);
  assert.equal(JSON.parse(w.localStorage.getItem(KEY + 'color-palette-generator')).harmony, 'mono');
  assert.equal(w.localStorage.getItem('smallapps:web:color-palette-generator'), null);
  put(w, field(w, 'Variable name'), 'shop');
  await goTo(w, '#/draw/pad'); await goTo(w, '#/colour/palette');
  assert.equal(field(w, 'Variable name').value, 'shop'); // the same page as it was, before it was even saved
  const kept = w.localStorage.getItem(KEY + 'color-palette-generator');
  w.close();
  w = await reopen('#/colour/palette', { [KEY + 'color-palette-generator']: kept });
  assert.equal(field(w, 'Palette type').value, 'mono'); assert.match(result(w), /--shop-1/);
  w.close();
});

test('the suite is listed with the others, and links to them', async () => {
  const w = await boot();
  const links = $$(w, '.su-navfoot a').map(a => a.getAttribute('href'));
  for (const id of ['calculator-converter', 'money', 'health', 'text-writing']) {
    assert.ok(links.includes(`../${id}/index.html`), id);
    assert.ok(require(`../${id}/tools.js`).meta.others.some(o => o.href === '../design-media/index.html' && o.name === 'Design Studio'), id);
  }
  assert.match(page.HTML, /img-src 'self' data: blob:; media-src 'self' blob:/); // pictures, sound and video made on the page can be shown
  w.close();
});
