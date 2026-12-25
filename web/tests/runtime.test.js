// Tests of the shared web runtime (shared/runtime.js) with a small fake app in jsdom.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const { JSDOM } = require('jsdom');

const SHARED = path.resolve(__dirname, '..', 'shared');
const LIB = fs.readFileSync(path.join(SHARED, 'lib.js'), 'utf8');
const RUNTIME = fs.readFileSync(path.join(SHARED, 'runtime.js'), 'utf8');

/** Boots the runtime for `spec`, with `saved` already in localStorage. */
function boot(spec, saved, storage, setup) {
  const dom = new JSDOM('<!doctype html><div id="app"></div>', { url: 'http://localhost/web/apps/fake/index.html', runScripts: 'outside-only', pretendToBeVisual: true });
  const w = dom.window;
  if (setup) setup(w);
  if (saved) w.localStorage.setItem('smallapps:web:fake', JSON.stringify(saved));
  for (const k of Object.keys(storage || {})) w.localStorage.setItem(k, storage[k]);
  w.eval(LIB);
  w.SmallApp = { meta: { slug: 'fake', name: 'Fake' }, spec };
  w.eval(RUNTIME);
  return w;
}
const stored = w => JSON.parse(w.localStorage.getItem('smallapps:web:fake'));
// Values live in the jsdom realm; copy them into this realm before deepEqual.
const vals = w => JSON.parse(JSON.stringify(w.SmallRuntime.getValues()));

test('function defaults are evaluated fresh, other saved values are restored', () => {
  const spec = {
    inputs: [
      { id: 'when', label: 'Date', type: 'date', value: () => '2026-12-16' },
      { id: 'n', label: 'Count', type: 'number', value: '1' },
      { id: 'toString', label: 'Odd id', type: 'text', value: 'x' }
    ],
    compute: v => ({ items: [{ label: 'Echo', value: v.when + ' ' + v.n }] })
  };
  const w = boot(spec, { when: '2026-12-15', n: '5' });
  assert.equal(w.SmallRuntime.getValues().when, '2026-12-16'); // not yesterday's saved default
  assert.equal(w.SmallRuntime.getValues().n, '5');
  assert.equal(w.SmallRuntime.getValues().toString, 'x');      // inherited key in saved data is not read
  w.close();
});

test('bars respect a given max and otherwise scale to the largest', () => {
  const spec = {
    inputs: [{ id: 'n', label: 'N', type: 'number', value: '1' }],
    compute: () => ({ bars: [
      { label: 'Progress', value: 25, max: 100 }, // 25 of 100 -> 25%
      { label: 'Big', value: 50 },                // largest -> 100%
      { label: 'Small', value: 10 },              // 10 / 50 -> 20%
      { label: 'Over', value: 150, max: 100 }     // capped at 100%
    ] })
  };
  const w = boot(spec);
  const widths = [...w.document.querySelectorAll('.sa-bar-fill')].map(e => e.style.width);
  assert.deepEqual(widths, ['25%', '100%', '20%', '100%']);
  w.close();

  const w2 = boot({ inputs: spec.inputs, compute: () => ({ barsMax: 200, bars: [{ label: 'A', value: 50 }, { label: 'B', value: 100 }] }) });
  assert.deepEqual([...w2.document.querySelectorAll('.sa-bar-fill')].map(e => e.style.width), ['25%', '50%']);
  w2.close();
});

test('a negative bar is drawn in the loss colour with the same length rule', () => {
  const w = boot({ inputs: [{ id: 'n', label: 'N', type: 'number', value: '1' }], compute: () => ({ bars: [{ label: 'Gain', value: 40 }, { label: 'Loss', value: -20 }] }) });
  const fills = [...w.document.querySelectorAll('.sa-bar-fill')];
  assert.deepEqual(fills.map(e => e.style.width), ['100%', '50%']); // 20 / 40
  assert.deepEqual(fills.map(e => e.classList.contains('sa-bar-neg')), [false, true]);
  w.close();
});

test('Reset asks before clearing saved rows', () => {
  const spec = {
    inputs: [
      { id: 'title', label: 'Title', type: 'text', value: 'Budget' },
      { id: 'items', label: 'Items', type: 'rows', columns: [{ id: 'name', label: 'Name' }, { id: 'amount', label: 'Amount', type: 'number' }], value: [] }
    ],
    compute: v => ({ items: [{ label: 'Rows', value: v.items.length }] })
  };
  const rows = [{ name: 'Rent', amount: '1200' }, { name: 'Food', amount: '300' }];
  const w = boot(spec, { title: 'Mine', items: rows });
  const d = w.document;
  const resetBtn = d.querySelector('.sa-reset'), box = d.querySelector('.sa-confirm');
  assert.equal(box.hidden, true);

  resetBtn.click();
  assert.equal(box.hidden, false, 'confirmation shown');
  assert.equal(resetBtn.hidden, true);
  assert.deepEqual(vals(w).items, rows, 'nothing cleared yet');

  d.querySelector('.sa-reset-cancel').click();
  assert.equal(box.hidden, true);
  assert.deepEqual(vals(w).items, rows, 'cancel keeps the rows');
  assert.deepEqual(stored(w).items, rows);

  resetBtn.click();
  d.querySelector('.sa-reset-yes').click();
  assert.deepEqual(vals(w), { title: 'Budget', items: [] });
  assert.deepEqual(stored(w), { title: 'Budget', items: [] });
  assert.equal(box.hidden, true);
  assert.equal(resetBtn.hidden, false);

  // Nothing to lose: Reset acts at once without asking.
  resetBtn.click();
  assert.equal(box.hidden, true);
  assert.deepEqual(vals(w), { title: 'Budget', items: [] });
  w.close();
});

// Everything this app keeps in localStorage, to carry over to the next boot ("the next day").
function storageOf(w) {
  const out = {};
  for (let i = 0; i < w.localStorage.length; i++) { const k = w.localStorage.key(i); out[k] = w.localStorage.getItem(k); }
  return out;
}
function typeInto(w, id, text) {
  const f = w.document.getElementById('f_' + id);
  f.value = text;
  f.dispatchEvent(new w.Event('input', { bubbles: true }));
}

test('an untouched function default is fresh the next day, an edited one is restored', () => {
  let today = '2026-12-16';
  const spec = {
    inputs: [
      { id: 'when', label: 'Date', type: 'date', value: () => today },
      { id: 'month', label: 'Month', type: 'text', value: () => today.slice(0, 7) },
      { id: 'n', label: 'Count', type: 'number', value: '1' }
    ],
    compute: v => ({ items: [{ label: 'Echo', value: v.when + ' ' + v.month + ' ' + v.n }] })
  };
  const w = boot(spec);
  typeInto(w, 'n', '7');          // a plain input: saved as before
  typeInto(w, 'month', '2026-11'); // the user picks another month
  assert.deepEqual(stored(w), { when: '2026-12-16', month: '2026-11', n: '7' });
  assert.deepEqual(JSON.parse(w.localStorage.getItem('smallapps:web:fake:edited')), ['month']);
  const day1 = storageOf(w);
  w.close();

  today = '2027-01-05'; // next visit, weeks later
  const w2 = boot(spec, null, day1);
  assert.equal(vals(w2).when, '2027-01-05', 'untouched date follows today');
  assert.equal(vals(w2).month, '2026-11', 'chosen month is kept');
  assert.equal(vals(w2).n, '7');
  assert.equal(w2.document.getElementById('f_month').value, '2026-11');

  // Setting it back to the current default makes it fresh again.
  typeInto(w2, 'month', '2027-01');
  assert.equal(w2.localStorage.getItem('smallapps:web:fake:edited'), null);
  const day2 = storageOf(w2);
  w2.close();
  today = '2027-02-01';
  const w3 = boot(spec, null, day2);
  assert.equal(vals(w3).month, '2027-02');

  // Reset forgets the edits: the default is fresh again.
  typeInto(w3, 'when', '2020-01-01');
  assert.equal(vals(w3).when, '2020-01-01');
  w3.SmallRuntime.reset();
  assert.equal(w3.localStorage.getItem('smallapps:web:fake:edited'), null);
  const day3 = storageOf(w3);
  w3.close();
  today = '2027-02-02';
  const w4 = boot(spec, null, day3);
  assert.equal(vals(w4).when, '2027-02-02');
  w4.close();
});

test('rows with a function default are restored once edited', () => {
  const spec = {
    inputs: [{ id: 'items', label: 'Items', type: 'rows', columns: [{ id: 'name', label: 'Name' }], value: () => [{ name: 'Example' }] }],
    compute: v => ({ items: [{ label: 'Rows', value: v.items.map(r => r.name).join('|') }] })
  };
  const w = boot(spec);
  assert.deepEqual(vals(w).items, [{ name: 'Example' }]);
  const cell = w.document.querySelector('.sa-rows-table tbody input');
  cell.value = 'Rent';
  cell.dispatchEvent(new w.Event('input', { bubbles: true }));
  [...w.document.querySelectorAll('.sa-rows button')].find(b => b.textContent.startsWith('+ Add')).click();
  assert.deepEqual(vals(w).items, [{ name: 'Rent' }, { name: '' }]);
  const saved = storageOf(w);
  w.close();

  const w2 = boot(spec, null, saved);
  assert.deepEqual(vals(w2).items, [{ name: 'Rent' }, { name: '' }]);
  assert.deepEqual([...w2.document.querySelectorAll('.sa-rows-table tbody input')].map(i => i.value), ['Rent', '']);
  w2.close();

  // Saved data from before this change (no edited list) still gets the fresh default.
  const w3 = boot(spec, { items: [{ name: 'Old' }] });
  assert.deepEqual(vals(w3).items, [{ name: 'Example' }]);
  w3.close();
});

test('compute gets a deep copy: changing rows there never changes saved values', () => {
  const rows = [{ name: 'Rent', amount: '1200' }];
  const spec = {
    inputs: [{ id: 'items', label: 'Items', type: 'rows', columns: [{ id: 'name', label: 'Name' }, { id: 'amount', label: 'Amount' }], value: [] }],
    compute: v => {
      v.items[0].name = 'CHANGED';
      v.items.push({ name: 'extra', amount: '1' });
      v.other = 1;
      return { items: [{ label: 'Rows', value: v.items.length }] };
    }
  };
  const w = boot(spec, { items: rows });
  w.SmallRuntime.run();
  assert.deepEqual(vals(w), { items: rows });
  w.document.querySelector('.sa-rows-table tbody input').dispatchEvent(new w.Event('input', { bubbles: true })); // saves
  assert.deepEqual(stored(w), { items: rows });
  assert.equal(w.SmallRuntime.lastResult().items[0].value, 2);
  w.close();
});

/** Catches the runtime's downloads: [{ name, bytes }]. */
function catchDownloads(w) {
  const got = [];
  let last = null;
  w.URL.createObjectURL = b => { last = b; return 'blob:fake'; };
  w.URL.revokeObjectURL = () => {};
  w.HTMLAnchorElement.prototype.click = function () { got.push({ name: this.download, blob: last }); };
  return got;
}
function bytesOf(w, blob) {
  return new Promise((res, rej) => {
    const r = new w.FileReader();
    r.onload = () => res(Buffer.from(new Uint8Array(r.result)));
    r.onerror = rej;
    r.readAsArrayBuffer(blob);
  });
}

test('Download CSV starts with a UTF-8 BOM and defuses formulas', async () => {
  const spec = {
    inputs: [{ id: 'n', label: 'N', type: 'number', value: '1' }],
    compute: () => ({ table: { columns: ['Name', 'Amount'], rows: [['کراچی', -5], ['=HYPERLINK("http://x")', '+1'], ['@cmd', '-1,234.50'], ['Café', '- note']] } })
  };
  const w = boot(spec);
  const got = catchDownloads(w);
  [...w.document.querySelectorAll('.sa-toolbar button')].find(b => b.textContent === 'Download CSV').click();
  assert.equal(got.length, 1);
  assert.equal(got[0].name, 'fake.csv');
  const bytes = await bytesOf(w, got[0].blob);
  assert.deepEqual([...bytes.subarray(0, 3)], [0xEF, 0xBB, 0xBF]);
  assert.equal(bytes.subarray(3).toString('utf8'),
    'Name,Amount\nکراچی,-5\n"\'=HYPERLINK(""http://x"")",+1\n\'@cmd,"-1,234.50"\nCafé,\'- note');
  w.close();
});

test('a CSV text download gets a BOM once; other downloads get none', async () => {
  let text = 'a,b\n1,2';
  const spec = { inputs: [{ id: 'n', label: 'N', type: 'number', value: '1' }], compute: () => ({ text, filename: 'x.csv', mime: 'text/csv' }) };
  const w = boot(spec);
  const got = catchDownloads(w);
  const dl = () => [...w.document.querySelectorAll('.sa-toolbar button')].find(b => b.textContent === 'Download').click();
  dl();
  assert.deepEqual([...(await bytesOf(w, got[0].blob))], [0xEF, 0xBB, 0xBF, ...Buffer.from('a,b\n1,2')]);
  text = '\uFEFFa'; w.SmallRuntime.run(); dl();
  assert.deepEqual([...(await bytesOf(w, got[1].blob))], [0xEF, 0xBB, 0xBF, 0x61]);
  w.close();
  const w2 = boot({ inputs: spec.inputs, compute: () => ({ text: 'hi', filename: 'x.txt' }) });
  const got2 = catchDownloads(w2);
  [...w2.document.querySelectorAll('.sa-toolbar button')].find(b => b.textContent === 'Download').click();
  assert.deepEqual([...(await bytesOf(w2, got2[0].blob))], [0x68, 0x69]);
  w2.close();
});

function pickFile(w, id, bytes, name) {
  const input = w.document.getElementById('f_' + id);
  const file = new w.File([new w.Uint8Array(bytes)], name);
  Object.defineProperty(input, 'files', { value: [file], configurable: true });
  input.dispatchEvent(new w.Event('change', { bubbles: true }));
}
const settle = async (w, check) => { for (let i = 0; i < 100 && !check(); i++) await new Promise(r => setTimeout(r, 10)); };

test('a binary file input gives compute the bytes; text stays the default', async () => {
  const seen = [];
  const spec = {
    inputs: [
      { id: 'bin', label: 'Binary', type: 'file', binary: true },
      { id: 'txt', label: 'Text', type: 'file' }
    ],
    compute: v => {
      seen.push({ bin: v.bin, txt: v.txt });
      return { items: [{ label: 'Bytes', value: v.bin && v.bin.length !== undefined ? Array.from(v.bin).join(' ') : 'none' }] };
    }
  };
  const w = boot(spec);
  assert.equal(vals(w).bin, '');
  pickFile(w, 'bin', [0, 255, 0x41, 0xC3], 'a.bin');
  await settle(w, () => typeof w.SmallRuntime.getValues().bin !== 'string');
  const v = w.SmallRuntime.getValues().bin;
  assert.equal(Object.prototype.toString.call(v), '[object Uint8Array]');
  assert.deepEqual(Array.from(v), [0, 255, 65, 195]);
  w.SmallRuntime.run();
  const last = seen[seen.length - 1];
  assert.deepEqual(Array.from(last.bin), [0, 255, 65, 195]);
  assert.notEqual(last.bin, v, 'compute gets its own copy of the bytes');
  assert.equal(w.SmallRuntime.lastResult().items[0].value, '0 255 65 195');
  assert.equal(L_hasOwn(stored(w), 'bin'), false, 'bytes are not written to localStorage');

  pickFile(w, 'txt', [0x68, 0xC3, 0xA9], 't.txt'); // "hé" in UTF-8
  await settle(w, () => w.SmallRuntime.getValues().txt !== '');
  assert.equal(w.SmallRuntime.getValues().txt, 'hé');
  assert.equal(stored(w).txt, 'hé');
  w.close();
});
const L_hasOwn = (o, k) => Object.prototype.hasOwnProperty.call(o, k);

test('a noSave input (a password) is never written to storage or read back from it', () => {
  const spec = {
    inputs: [
      { id: 'pw', label: 'Password', type: 'text', value: 'example', noSave: true },
      { id: 'n', label: 'Count', type: 'number', value: '1' }
    ],
    compute: v => ({ items: [{ label: 'Echo', value: v.pw + ' ' + v.n }] })
  };
  const w = boot(spec, { pw: 'old secret', n: '4' });
  assert.equal(w.SmallRuntime.getValues().pw, 'example'); // an old saved password is ignored
  assert.equal(w.SmallRuntime.getValues().n, '4');
  typeInto(w, 'pw', 'my real password');
  typeInto(w, 'n', '9');
  assert.equal(w.SmallRuntime.getValues().pw, 'my real password');
  assert.deepEqual(stored(w), { n: '9' });
  assert.ok(!JSON.stringify(storageOf(w)).includes('my real password'));
});

// ---- Images: a fake 2D canvas stands in for the browser's (jsdom has none) ----
/** Installs a canvas that records its calls; toBlob answers with `encodeAs` (default: the type asked for). */
function fakeCanvas(w, opts) {
  const o = opts || {};
  const calls = [];
  w.CanvasRenderingContext2D = function () {};
  w.ImageData = class { constructor(data, width, height) { this.data = data; this.width = width; this.height = height; } };
  w.HTMLCanvasElement.prototype.getContext = function () {
    const c = this;
    return {
      save() {}, restore() {}, translate(x, y) { calls.push(['translate', x, y]); }, rotate(a) { calls.push(['rotate', a]); },
      measureText: t => ({ width: t.length * 10 }),
      fillText(t, x, y) { calls.push(['fillText', t, x, y]); }, strokeText(t, x, y) { calls.push(['strokeText', t, x, y]); },
      putImageData(img, x, y) { calls.push(['putImageData', img.width, img.height, Array.from(img.data)]); },
      drawImage(im, x, y, ww, hh) { calls.push(['drawImage', ww, hh]); },
      beginPath() {}, moveTo(x, y) { calls.push(['moveTo', x, y]); }, lineTo(x, y) { calls.push(['lineTo', x, y]); }, stroke() { calls.push(['stroke']); },
      arc(x, y, r) { calls.push(['arc', x, y, r]); }, fill() { calls.push(['fill']); }, setTransform() {}, clearRect() {},
      fillRect(x, y, ww, hh) { calls.push(['fillRect', x, y, ww, hh]); },
      getImageData: (x, y, ww, hh) => ({ data: new w.Uint8ClampedArray(ww * hh * 4).fill(7) }),
      set font(v) { calls.push(['font', v]); }, set fillStyle(v) { calls.push(['fillStyle', v]); },
      set textAlign(v) { this._a = v; }, get textAlign() { return this._a; }, set textBaseline(v) { this._b = v; }, get textBaseline() { return this._b; },
      canvas: c
    };
  };
  w.HTMLCanvasElement.prototype.toBlob = function (cb, type, quality) {
    calls.push(['toBlob', type, quality]);
    const t = o.encodeAs || type || 'image/png';
    setTimeout(() => cb(new w.Blob([new Uint8Array(o.bytes || [137, 80, 78, 71, 1, 2, 3])], { type: t })), 0);
  };
  return calls;
}
const img1 = (w) => ({ width: 2, height: 1, data: new w.Uint8ClampedArray([255, 0, 0, 255, 0, 0, 255, 128]) });
const btnText = w => [...w.document.querySelectorAll('.sa-image-download')].map(b => b.textContent);

test('an image result shows a preview and a Download button with the encoded size', async () => {
  let calls;
  const w = boot({
    inputs: [{ id: 'n', label: 'N', type: 'number', value: '1' }],
    compute: () => ({ image: { width: 2, height: 1, data: new Uint8ClampedArray([255, 0, 0, 255, 0, 0, 255, 128]), format: 'image/jpeg', quality: 0.8, filename: 'My photo.png', labels: [{ text: 'Hello', x: 1, y: 0.5, size: 12, color: '#ffffff' }] }, items: [{ label: 'Size', value: '2 × 1' }] })
  }, null, null, x => { calls = fakeCanvas(x); });
  const d = w.document;
  const canvas = d.querySelector('.sa-results canvas.sa-image-canvas');
  assert.ok(canvas, 'preview canvas shown');
  assert.equal(canvas.getAttribute('width'), '2');
  assert.match(d.querySelector('.sa-figcaption').textContent, /2 × 1 px/);
  assert.deepEqual(calls.find(c => c[0] === 'putImageData'), ['putImageData', 2, 1, [255, 0, 0, 255, 0, 0, 255, 128]]);
  assert.ok(calls.some(c => c[0] === 'fillText' && c[1] === 'Hello'), 'label drawn');
  assert.deepEqual(calls.find(c => c[0] === 'toBlob'), ['toBlob', 'image/jpeg', 0.8]);
  await settle(w, () => !d.querySelector('.sa-image-download').disabled);
  assert.deepEqual(btnText(w), ['Download JPEG (7 bytes)']);
  const got = catchDownloads(w);
  d.querySelector('.sa-image-download').click();
  assert.equal(got[0].name, 'My-photo.jpg');
  assert.equal(got[0].blob.type, 'image/jpeg');
  assert.equal(d.querySelector('.sa-error'), null);
  w.close();
});

test('when the browser cannot encode WebP the download falls back to PNG with a visible note', async () => {
  const w = boot({ inputs: [{ id: 'n', label: 'N', type: 'number', value: '1' }], compute: () => ({ image: Object.assign(img1(globalThis), { format: 'image/webp', filename: 'out' }) }) },
    null, null, x => { fakeCanvas(x, { encodeAs: 'image/png' }); });
  await settle(w, () => !w.document.querySelector('.sa-image-download').disabled);
  assert.deepEqual(btnText(w), ['Download PNG (7 bytes)']);
  assert.match(w.document.querySelector('.sa-figure .sa-note').textContent, /cannot save WebP files, so this download is PNG/);
  const got = catchDownloads(w);
  w.document.querySelector('.sa-image-download').click();
  assert.equal(got[0].name, 'out.png');
  w.close();
});

test('without a canvas an image result is explained, never an error; a bad image result is not drawn', () => {
  const w = boot({ inputs: [{ id: 'n', label: 'N', type: 'number', value: '1' }], compute: () => ({ image: img1(globalThis), items: [{ label: 'A', value: 1 }] }) });
  assert.equal(w.document.querySelector('.sa-error'), null);
  assert.equal(w.document.querySelector('.sa-image-download'), null);
  assert.match(w.document.querySelector('.sa-figure').textContent, /cannot draw the preview/);
  w.close();
  const w2 = boot({ inputs: [{ id: 'n', label: 'N', type: 'number', value: '1' }], compute: () => ({ image: { width: 3, height: 1, data: new Uint8ClampedArray(4) } }) }, null, null, x => { fakeCanvas(x); x.console.error = () => {}; });
  assert.match(w2.document.querySelector('.sa-figure').textContent, /could not be shown \(pixel data does not match the size\)/);
  w2.close();
});

test('an svg result is shown through an <img> data URL, never inserted as HTML', async () => {
  const svg = '<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10" onload="alert(1)"><script>alert(2)</script><rect width="10" height="10"/></svg>';
  const w = boot({ inputs: [{ id: 'n', label: 'N', type: 'number', value: '1' }], compute: () => ({ svg, svgFilename: 'qr code.svg', items: [{ label: 'A', value: 1 }] }) });
  const d = w.document;
  assert.equal(d.querySelector('svg'), null, 'no live svg element');
  assert.equal(d.querySelector('script'), null, 'no script element');
  assert.ok(!d.body.innerHTML.includes('<script>alert'), 'markup not in the page');
  const im = d.querySelector('img.sa-image-svg');
  assert.ok(im.getAttribute('src').startsWith('data:image/svg+xml;charset=utf-8,'));
  assert.equal(decodeURIComponent(im.getAttribute('src').split(',').slice(1).join(',')), svg);
  assert.match(btnText(w)[0], /^Download SVG \(\d+ bytes\)$/);
  const got = catchDownloads(w);
  d.querySelector('.sa-image-download').click();
  assert.equal(got[0].name, 'qr-code.svg');
  assert.equal((await bytesOf(w, got[0].blob)).toString('utf8'), svg);
  w.close();
});

test('several images each get a Download button, and ico packs the chosen PNGs', async () => {
  const w = boot({ inputs: [{ id: 'n', label: 'N', type: 'number', value: '1' }],
    compute: () => ({ images: [Object.assign(img1(globalThis), { filename: 'a' }), Object.assign(img1(globalThis), { filename: 'b', format: 'image/webp' })], ico: { filename: 'favicon.ico', from: [0] } }) },
    null, null, x => { fakeCanvas(x, { bytes: [1, 2, 3] }); });
  const d = w.document;
  await settle(w, () => d.querySelector('.sa-ico-download') && !d.querySelector('.sa-ico-download').disabled);
  assert.deepEqual(btnText(w), ['Download PNG (3 bytes)', 'Download WebP (3 bytes)']);
  assert.equal(d.querySelector('.sa-ico-download').textContent, 'Download favicon.ico (25 bytes)'); // 6 + 16 + 3
  const got = catchDownloads(w);
  d.querySelector('.sa-ico-download').click();
  const bytes = await bytesOf(w, got[0].blob);
  assert.deepEqual([...bytes.subarray(0, 6)], [0, 0, 1, 0, 1, 0]);
  assert.deepEqual([...bytes.subarray(22)], [1, 2, 3]);
  w.close();
});

/** A fake <img> that "loads" any blob URL at the given natural size. */
function fakeImage(w, width, height, broken) {
  w.URL.createObjectURL = () => 'blob:fake'; w.URL.revokeObjectURL = () => {};
  w.Image = class { set src(v) { this.naturalWidth = width; this.naturalHeight = height; setTimeout(() => (broken ? this.onerror() : this.onload()), 0); } };
}

test('an image input decodes the file, gives compute plain RGBA, and is never saved', async () => {
  const seen = [];
  const spec = { inputs: [{ id: 'img', label: 'Photo', type: 'image' }, { id: 'n', label: 'N', type: 'number', value: '3' }],
    compute: v => { seen.push(v.img); return { items: [{ label: 'Image', value: v.img ? v.img.width + 'x' + v.img.height : 'none' }] }; } };
  const w = boot(spec, null, null, x => { fakeCanvas(x); fakeImage(x, 3, 2); });
  assert.equal(w.document.getElementById('f_img').getAttribute('type'), 'file');
  pickFile(w, 'img', [1, 2, 3], 'cat.png');
  await settle(w, () => w.SmallRuntime.lastResult().items[0].value !== 'none');
  const got = seen[seen.length - 1];
  assert.equal(got.width, 3); assert.equal(got.height, 2);
  assert.equal(got.data.length, 24); assert.equal(got.data[0], 7);
  assert.equal(got.name, 'cat.png'); assert.equal(got.size, 3);
  typeInto(w, 'n', '4');
  assert.deepEqual(stored(w), { n: '4' }, 'image not written to storage');
  w.close();
});

test('an image input refuses a huge or unreadable picture with a friendly message', async () => {
  const spec = { inputs: [{ id: 'img', label: 'Photo', type: 'image' }], compute: v => ({ items: [{ label: 'Image', value: v.img ? 'yes' : 'none' }] }) };
  const w = boot(spec, null, null, x => { fakeCanvas(x); fakeImage(x, 10000, 5000); });
  pickFile(w, 'img', [1], 'huge.jpg');
  await settle(w, () => w.document.querySelector('.sa-error'));
  assert.match(w.document.querySelector('.sa-error').textContent, /10,000 × 5,000 pixels \(50\.0 megapixels\)\. The limit is 40 megapixels/);
  w.close();
  const w2 = boot(spec, null, null, x => { fakeCanvas(x); fakeImage(x, 1, 1, true); });
  pickFile(w2, 'img', [1], 'photo.heic');
  await settle(w2, () => w2.document.querySelector('.sa-error'));
  assert.match(w2.document.querySelector('.sa-error').textContent, /not an image this browser can open/);
  assert.equal(w2.SmallRuntime.getValues().img, '');
  w2.close();
});

test('an image made from a chosen file says how much smaller (or not) the download is', async () => {
  let orig = 70;
  const w = boot({ inputs: [{ id: 'n', label: 'N', type: 'number', value: '1' }], compute: () => ({ image: Object.assign(img1(globalThis), { format: 'image/jpeg', originalBytes: orig }) }) },
    null, null, x => { fakeCanvas(x); });
  await settle(w, () => w.document.querySelector('.sa-image-compare'));
  assert.equal(w.document.querySelector('.sa-image-compare').textContent, '90% smaller than the original (70 bytes).'); // 7 of 70 bytes
  orig = 5; w.SmallRuntime.run();
  await settle(w, () => w.document.querySelector('.sa-image-compare'));
  assert.match(w.document.querySelector('.sa-image-compare').textContent, /^Not smaller than the original \(5 bytes\): keep the original/);
  w.close();
});

test('an svg preview can leave the download to the app (svgDownload: false)', () => {
  const w = boot({ inputs: [{ id: 'n', label: 'N', type: 'number', value: '1' }], compute: () => ({ svg: '<svg xmlns="http://www.w3.org/2000/svg" width="4" height="4"/>', svgDownload: false, text: 'x', filename: 'print.svg' }) });
  assert.ok(w.document.querySelector('img.sa-image-svg'));
  assert.equal(w.document.querySelector('.sa-image-download'), null);
  assert.ok([...w.document.querySelectorAll('.sa-toolbar button')].some(b => b.textContent === 'Download'));
  w.close();
});

// ---- Drawing pads (type: 'draw') ----
/** Pointer event at client x, y on the pad canvas (jsdom has no PointerEvent, so a MouseEvent of that type). */
function pointer(w, type, x, y) {
  const c = w.document.querySelector('.sa-draw-canvas');
  const e = new w.MouseEvent(type, { clientX: x, clientY: y, bubbles: true, cancelable: true, button: 0 });
  Object.defineProperty(e, 'pointerId', { value: 1 });
  c.dispatchEvent(e);
}
/** Makes the pad canvas appear on screen at 0, 0 with the given size in CSS pixels. */
function onScreen(w, width, height) {
  w.document.querySelector('.sa-draw-canvas').getBoundingClientRect = () => ({ left: 0, top: 0, width, height, right: width, bottom: height });
}
const pressed = w => [...w.document.querySelectorAll('.sa-draw [aria-pressed=true]')].map(b => b.getAttribute('aria-label') || b.textContent);

test('a freehand pad turns pointer strokes into strokes and pixels for compute, never saved, with undo and clear', () => {
  const seen = [];
  const spec = { inputs: [{ id: 'pad', label: 'Signature', type: 'draw', width: 100, height: 50, colors: ['#000000', '#0000ff'], sizes: [2, 4], eraser: true },
    { id: 'n', label: 'N', type: 'number', value: '1' }],
    compute: v => { seen.push(v.pad); return { items: [{ label: 'Strokes', value: v.pad.strokes.length }] }; } };
  const w = boot(spec, null, null, x => { fakeCanvas(x); });
  const d = w.document;
  assert.equal(d.querySelector('.sa-draw-canvas').style.touchAction, 'none');
  assert.equal(d.querySelector('.sa-draw-undo').disabled, true);
  assert.equal(d.querySelector('.sa-draw-clear').disabled, true);
  assert.deepEqual(pressed(w), ['Colour #000000']);
  onScreen(w, 200, 100); // shown at twice its size: client (20, 20) is pad point (10, 10)
  pointer(w, 'pointerdown', 20, 20); pointer(w, 'pointermove', 40, 20); pointer(w, 'pointermove', 40.4, 20); pointer(w, 'pointermove', 60, 20); pointer(w, 'pointerup', 60, 20);
  w.SmallRuntime.run();
  const got = seen[seen.length - 1];
  // The move to 40.4 is 0.2 pad pixels from the last point, under the 0.5 step, so it is skipped.
  assert.deepEqual(JSON.parse(JSON.stringify(got.strokes)), [{ color: '#000000', size: 2, erase: false, points: [[10, 10], [20, 10], [30, 10]] }]);
  assert.equal(got.width, 100); assert.equal(got.height, 50); assert.equal(got.data.length, 100 * 50 * 4);
  // Pen 2 along y = 10: pixel (20, 9) has its centre 0.5 away (full ink); pixel (20, 12) is 2.5 away (none).
  assert.equal(got.data[(9 * 100 + 20) * 4 + 3], 255);
  assert.equal(got.data[(12 * 100 + 20) * 4 + 3], 0);
  typeInto(w, 'n', '2');
  assert.deepEqual(stored(w), { n: '2' }, 'the drawing is never written to storage');
  // Blue with the eraser picked: the eraser wins over the colour, and is drawn as an erase stroke.
  d.querySelectorAll('.sa-draw-swatch')[1].click();
  d.querySelector('.sa-draw-mode').click();
  assert.deepEqual(pressed(w), ['Eraser']);
  d.querySelector('.sa-draw-size').value = '4'; d.querySelector('.sa-draw-size').dispatchEvent(new w.Event('change'));
  pointer(w, 'pointerdown', 100, 50); pointer(w, 'pointerup', 100, 50);
  w.SmallRuntime.run();
  assert.deepEqual(JSON.parse(JSON.stringify(seen[seen.length - 1].strokes[1])), { color: '#0000ff', size: 4, erase: true, points: [[50, 25]] });
  d.querySelector('.sa-draw-undo').click(); w.SmallRuntime.run();
  assert.equal(seen[seen.length - 1].strokes.length, 1);
  d.querySelector('.sa-draw-clear').click(); w.SmallRuntime.run();
  assert.equal(seen[seen.length - 1].strokes.length, 0);
  assert.equal(seen[seen.length - 1].data[(9 * 100 + 20) * 4 + 3], 0, 'pixels cleared too');
  assert.match(d.querySelector('.sa-draw-status').textContent, /Undo brings it back/);
  d.querySelector('.sa-draw-undo').click(); w.SmallRuntime.run();
  assert.equal(seen[seen.length - 1].strokes.length, 1, 'undo brings a cleared drawing back');
  assert.equal(seen[seen.length - 1].data[(9 * 100 + 20) * 4 + 3], 255);
  w.close();
});

test('a grid pad fills cells by tap and drag, flood-fills, resizes and undoes', () => {
  const seen = [];
  const spec = { inputs: [{ id: 'art', label: 'Pixel art', type: 'draw', grid: { size: 8, sizes: [8, 16] }, colors: ['#ff0000', '#00ff00'], eraser: true, fill: true }],
    compute: v => { seen.push(v.art); return { items: [{ label: 'Filled', value: v.art.cells.filter(Boolean).length }] }; } };
  const w = boot(spec, null, null, x => { fakeCanvas(x); });
  const d = w.document, last = () => seen[seen.length - 1];
  assert.equal(w.SmallRuntime.getValues().art.cells.length, 64);
  onScreen(w, 160, 160); // 8 cells of 20 CSS pixels
  // Tap the cell in column 1 of row 0, then drag to column 4: the cells between are filled too (no gaps).
  pointer(w, 'pointerdown', 25, 5); pointer(w, 'pointermove', 85, 5); pointer(w, 'pointerup', 85, 5);
  w.SmallRuntime.run();
  assert.deepEqual(JSON.parse(JSON.stringify(last().cells.slice(0, 6))), ['', '#ff0000', '#ff0000', '#ff0000', '#ff0000', '']);
  assert.deepEqual(Array.from(last().data.slice(4, 8)), [255, 0, 0, 255]); // one pixel per cell
  assert.deepEqual(Array.from(last().data.slice(0, 4)), [0, 0, 0, 0]);
  // Fill in green from an empty cell: every empty cell connected to it (64 - 4 = 60) turns green.
  d.querySelectorAll('.sa-draw-swatch')[1].click();
  d.querySelector('.sa-draw-mode[data-mode=fill]').click();
  pointer(w, 'pointerdown', 5, 155); pointer(w, 'pointerup', 5, 155);
  w.SmallRuntime.run();
  assert.equal(last().cells.filter(c => c === '#00ff00').length, 60);
  assert.equal(last().cells.filter(c => c === '#ff0000').length, 4);
  d.querySelector('.sa-draw-undo').click(); w.SmallRuntime.run();
  assert.equal(last().cells.filter(Boolean).length, 4);
  // Growing to 16 × 16 keeps the drawing in the top-left corner; undo goes back to 8 × 8.
  const sel = d.querySelector('.sa-draw-grid-size');
  sel.value = '16'; sel.dispatchEvent(new w.Event('change'));
  w.SmallRuntime.run();
  assert.equal(last().cols, 16); assert.equal(last().cells.length, 256); assert.equal(last().cells[1], '#ff0000');
  assert.equal(last().data.length, 16 * 16 * 4);
  d.querySelector('.sa-draw-undo').click(); w.SmallRuntime.run();
  assert.equal(last().cols, 8); assert.equal(sel.value, '8');
  w.close();
});

test('rasterSvg draws an SVG through an <img> data URL onto a canvas and offers a PNG', async () => {
  let calls, src = null;
  const svg = '<svg xmlns="http://www.w3.org/2000/svg" width="4" height="2"><rect width="4" height="2" fill="red"/></svg>';
  const w = boot({ inputs: [{ id: 'n', label: 'N', type: 'number', value: '1' }], compute: () => ({ rasterSvg: { svg, width: 40, height: 20, background: '#ffffff', filename: 'logo' }, items: [{ label: 'Size', value: '40 × 20' }] }) },
    null, null, x => { calls = fakeCanvas(x); x.Image = class { set src(v) { src = v; setTimeout(() => this.onload(), 0); } }; });
  const d = w.document;
  await settle(w, () => !d.querySelector('.sa-raster .sa-image-download').disabled);
  assert.equal(src, 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg));
  assert.ok(calls.some(c => c[0] === 'fillRect' && c[3] === 40 && c[4] === 20), 'background painted first');
  assert.deepEqual(calls.find(c => c[0] === 'drawImage'), ['drawImage', 40, 20]);
  assert.deepEqual(calls.find(c => c[0] === 'toBlob'), ['toBlob', 'image/png', undefined]);
  assert.equal(d.querySelector('.sa-raster .sa-image-download').textContent, 'Download PNG (7 bytes)');
  const got = catchDownloads(w);
  d.querySelector('.sa-raster .sa-image-download').click();
  assert.equal(got[0].name, 'logo.png');
  w.close();
  // An SVG the browser cannot draw is explained, never an error.
  const w2 = boot({ inputs: [{ id: 'n', label: 'N', type: 'number', value: '1' }], compute: () => ({ rasterSvg: { svg: '<svg/>', width: 4, height: 4 } }) },
    null, null, x => { fakeCanvas(x); x.Image = class { set src(v) { setTimeout(() => this.onerror(), 0); } }; });
  await settle(w2, () => w2.document.querySelector('.sa-raster-problem'));
  assert.match(w2.document.querySelector('.sa-raster-problem').textContent, /could not draw this SVG/);
  assert.equal(w2.document.querySelector('.sa-error'), null);
  w2.close();
});

test('a pad without a canvas is explained; Reset asks before throwing a drawing away', () => {
  const spec = { inputs: [{ id: 'pad', label: 'Pad', type: 'draw', width: 40, height: 20 }], compute: v => ({ items: [{ label: 'Strokes', value: v.pad.strokes.length }] }) };
  const w0 = boot(spec);
  assert.match(w0.document.querySelector('.sa-draw-status').textContent, /cannot show a drawing pad/);
  assert.equal(w0.document.querySelector('.sa-error'), null);
  assert.equal(w0.SmallRuntime.lastResult().items[0].value, 0);
  w0.close();
  const w = boot(spec, null, null, x => { fakeCanvas(x); });
  const d = w.document;
  d.querySelector('.sa-reset').click(); // nothing drawn yet: resets at once
  assert.equal(d.querySelector('.sa-confirm').hidden, true);
  onScreen(w, 40, 20);
  pointer(w, 'pointerdown', 5, 5); pointer(w, 'pointerup', 5, 5);
  assert.equal(w.SmallRuntime.getValues().pad.strokes.length, 1);
  d.querySelector('.sa-reset').click();
  assert.equal(d.querySelector('.sa-confirm').hidden, false, 'asks first');
  d.querySelector('.sa-reset-yes').click();
  assert.equal(w.SmallRuntime.getValues().pad.strokes.length, 0);
  assert.equal(d.querySelectorAll('.sa-draw-canvas').length, 1, 'one fresh pad');
  w.close();
});

// ---- Audio, video and recorders: fakes stand in for Web Audio, <video>, getUserMedia and MediaRecorder ----
const LM = require('../shared/lib.js');

/** A Web Audio decoder that turns each file byte into one sample (byte / 255), at the rate asked for. */
function fakeAudioDecoder(w, opts) {
  const o = opts || {};
  w.OfflineAudioContext = class {
    constructor(ch, n, rate) { this.rate = rate; }
    decodeAudioData(buf, ok, bad) {
      const bytes = new Uint8Array(buf);
      if (o.broken || bytes[0] === 0xEE) return Promise.reject(new Error('EncodingError'));
      const len = o.length || bytes.length, rate = this.rate;
      const data = new w.Float32Array(Math.min(len, bytes.length)).map((x, i) => bytes[i] / 255);
      const buffer = { length: len, numberOfChannels: o.channels || 1, sampleRate: rate, getChannelData: () => data };
      if (o.callbacks) { setTimeout(() => ok(buffer), 0); return undefined; } // old Safari: callbacks, no promise
      return Promise.resolve(buffer);
    }
  };
}

test('an audio input decodes the file in the page, shares the samples between runs and is never saved', async () => {
  const seen = [];
  const spec = { inputs: [{ id: 'song', label: 'Audio file', type: 'audio', sampleRate: 8000 }, { id: 'n', label: 'N', type: 'number', value: '1' }],
    compute: v => { seen.push(v.song); const a = LM.audioInput(v.song); return { items: [{ label: 'Audio', value: a ? a.frames + ' frames at ' + a.sampleRate + ' Hz' : 'none' }] }; } };
  const w = boot(spec, null, null, x => { fakeAudioDecoder(x); x.URL.createObjectURL = () => 'blob:fake'; x.URL.revokeObjectURL = () => {}; });
  assert.equal(w.document.getElementById('f_song').getAttribute('type'), 'file');
  assert.match(w.document.getElementById('f_song').getAttribute('accept'), /audio\/\*/);
  pickFile(w, 'song', [0, 51, 255, 102], 'voice.mp3');
  await settle(w, () => w.SmallRuntime.lastResult().items[0].value !== 'none');
  assert.equal(w.SmallRuntime.lastResult().items[0].value, '4 frames at 8000 Hz');
  const a = seen[seen.length - 1];
  assert.deepEqual([...a.channels[0]].map(x => Math.round(x * 255)), [0, 51, 255, 102]);
  assert.equal(a.name, 'voice.mp3'); assert.equal(a.size, 4); assert.equal(a.duration, 4 / 8000);
  assert.ok(w.document.querySelector('.sa-media-preview audio'), 'the chosen file can be played to find cut points');
  typeInto(w, 'n', '2'); w.SmallRuntime.run();
  assert.equal(seen[seen.length - 1].channels[0], a.channels[0], 'samples are shared, not copied, on every run');
  assert.notEqual(seen[seen.length - 1].channels, a.channels, 'the list of channels is a fresh copy');
  assert.deepEqual(stored(w), { n: '2' }, 'audio is not written to storage');
  w.close();
});

test('an audio input explains a file it cannot decode, one that is too long, and a browser without Web Audio', async () => {
  const spec = { inputs: [{ id: 'song', label: 'Audio file', type: 'audio' }], compute: v => ({ items: [{ label: 'Audio', value: v.song ? 'yes' : 'none' }] }) };
  const w = boot(spec, null, null, x => fakeAudioDecoder(x));
  pickFile(w, 'song', [0xEE, 1], 'notes.wma');
  await settle(w, () => w.document.querySelector('.sa-error'));
  assert.match(w.document.querySelector('.sa-error').textContent, /not audio this browser can decode\. MP3, WAV/);
  assert.equal(w.SmallRuntime.getValues().song, '');
  w.close();
  const w2 = boot(spec, null, null, x => fakeAudioDecoder(x, { length: 70000000 }));
  pickFile(w2, 'song', [1, 2], 'long.mp3');
  await settle(w2, () => w2.document.querySelector('.sa-error'));
  assert.match(w2.document.querySelector('.sa-error').textContent, /This audio is too long to work on in the browser \(26:27\)\. The limit is about 24 minutes/); // 70,000,000 ÷ 44,100 Hz
  w2.close();
  const w3 = boot(spec, null, null, x => fakeAudioDecoder(x, { callbacks: true }));
  pickFile(w3, 'song', [9], 'a.wav');
  await settle(w3, () => w3.SmallRuntime.lastResult() && w3.SmallRuntime.lastResult().items[0].value === 'yes');
  assert.equal(w3.SmallRuntime.lastResult().items[0].value, 'yes', 'callback-style decoders (older Safari) work too');
  w3.close();
  const w4 = boot(spec);
  pickFile(w4, 'song', [1], 'a.mp3');
  await settle(w4, () => w4.document.querySelector('.sa-error'));
  assert.match(w4.document.querySelector('.sa-error').textContent, /cannot decode audio/);
  w4.close();
});

/** A <video> that "opens" any file at the given size and length and seeks at once; pictures show the time. */
function fakeVideo(w, o) {
  w.URL.createObjectURL = () => 'blob:fake'; w.URL.revokeObjectURL = () => {};
  const seeks = [];
  const P = w.HTMLMediaElement.prototype;
  Object.defineProperty(P, 'src', { configurable: true, get() { return this._src; }, set(v) { this._src = v; setTimeout(() => this.dispatchEvent(new w.Event(o.broken ? 'error' : 'loadedmetadata')), 0); } });
  Object.defineProperty(P, 'currentTime', { configurable: true, get() { return this._t || 0; }, set(t) {
    this._t = t; seeks.push(t);
    if (o.noLength && t > 1e6) { this._len = o.duration; setTimeout(() => this.dispatchEvent(new w.Event('durationchange')), 0); return; }
    setTimeout(() => this.dispatchEvent(new w.Event('seeked')), 0);
  } });
  Object.defineProperty(P, 'duration', { configurable: true, get() { return o.noLength ? (this._len || Infinity) : o.duration; } });
  Object.defineProperty(w.HTMLVideoElement.prototype, 'videoWidth', { configurable: true, get: () => o.width });
  Object.defineProperty(w.HTMLVideoElement.prototype, 'videoHeight', { configurable: true, get: () => o.height });
  const calls = fakeCanvas(w);
  const make = w.HTMLCanvasElement.prototype.getContext;
  w.HTMLCanvasElement.prototype.getContext = function () {
    const ctx = make.call(this);
    let shown = 0;
    ctx.drawImage = (im, x, y, ww, hh) => { shown = im.currentTime; calls.push(['drawImage', ww, hh]); };
    ctx.getImageData = (x, y, ww, hh) => ({ data: new w.Uint8ClampedArray(ww * hh * 4).fill(Math.round(shown * 10)) });
    return ctx;
  };
  return { seeks, calls };
}
const frameSpec = (times) => ({
  inputs: [{ id: 'clip', label: 'Video', type: 'video' }, { id: 'n', label: 'N', type: 'number', value: '1' }],
  compute: v => {
    const vid = LM.videoInput(v.clip);
    if (!vid) return { items: [{ label: 'Frames', value: 'none' }] };
    const f = LM.videoFrames(vid, times, 4, 2);
    if (!f) return { grab: LM.grabRequest('clip', times, 4, 2), items: [{ label: 'Frames', value: 'waiting' }] };
    return { items: [{ label: 'Frames', value: f.map(x => x.data[0]).join(',') }, { label: 'Size', value: vid.width + 'x' + vid.height + ', ' + vid.duration + ' s' }] };
  }
});

test('a video input gives compute its size and length; frames are grabbed when asked, once, then reused', async () => {
  let fake;
  const w = boot(frameSpec([0.5, 1.5]), null, null, x => { fake = fakeVideo(x, { width: 640, height: 360, duration: 2 }); });
  const last = () => w.SmallRuntime.lastResult().items[0].value;
  pickFile(w, 'clip', [1, 2, 3], 'holiday.mp4');
  await settle(w, () => last() !== 'none' && last() !== 'waiting');
  assert.equal(last(), '5,15'); // the pictures at 0.5 s and 1.5 s, in order
  assert.equal(w.SmallRuntime.lastResult().items[1].value, '640x360, 2 s');
  assert.deepEqual(fake.seeks, [0.5, 1.5]);
  assert.ok(fake.calls.some(c => c[0] === 'drawImage' && c[1] === 4 && c[2] === 2), 'drawn at the size asked for');
  assert.equal(w.document.querySelector('.sa-results').getAttribute('aria-busy'), null);
  typeInto(w, 'n', '5');
  await new Promise(r => setTimeout(r, 200));
  assert.equal(last(), '5,15');
  assert.deepEqual(fake.seeks, [0.5, 1.5], 'another change does not grab again');
  assert.deepEqual(stored(w), { n: '5' }, 'the video is never saved');
  w.close();
});

test('a video asks for a time past its end, has no length stored, or will not open: friendly answers', async () => {
  const w = boot(frameSpec([0.5, 3]), null, null, x => fakeVideo(x, { width: 640, height: 360, duration: 2 }));
  pickFile(w, 'clip', [1], 'short.mp4');
  await settle(w, () => w.document.querySelector('.sa-error'));
  assert.equal(w.document.querySelector('.sa-error').textContent, 'The video is only 0:02.0 long, so it has no picture at 0:03.0.');
  w.close();
  let fake;
  const w2 = boot(frameSpec([1]), null, null, x => { fake = fakeVideo(x, { width: 320, height: 240, duration: 7.5, noLength: true }); });
  pickFile(w2, 'clip', [1], 'recording.webm');
  await settle(w2, () => /^\d/.test(w2.SmallRuntime.lastResult().items[0].value));
  assert.equal(w2.SmallRuntime.lastResult().items[1].value, '320x240, 7.5 s', 'a browser recording without a stored length is measured');
  assert.equal(fake.seeks[0], 1e7);
  w2.close();
  const w3 = boot(frameSpec([1]), null, null, x => fakeVideo(x, { width: 1, height: 1, duration: 1, broken: true }));
  pickFile(w3, 'clip', [1], 'iphone.mov');
  await settle(w3, () => w3.document.querySelector('.sa-error'));
  assert.match(w3.document.querySelector('.sa-error').textContent, /not a video this browser can play\. MP4 \(H\.264\) and WebM/);
  w3.close();
});

/** Microphone, screen sharing and MediaRecorder. Each recording holds the bytes 1 2 3 4. */
function fakeRecording(w, o) {
  const opts = o || {};
  const log = { tracks: [], asked: [], recorders: [] };
  const track = kind => { const t = new w.EventTarget(); t.kind = kind; t.stopped = false; t.stop = () => { t.stopped = true; }; t.getSettings = () => ({ width: 1280, height: 720 }); log.tracks.push(t); return t; };
  const stream = list => ({ getTracks: () => list, getAudioTracks: () => list.filter(t => t.kind === 'audio') });
  Object.defineProperty(w, 'isSecureContext', { configurable: true, value: true });
  if (!opts.noRecorder) {
    w.MediaRecorder = class {
      constructor(s, op) { this.stream = s; this.mimeType = (op && op.mimeType) || ''; this.state = 'inactive'; log.recorders.push(this); }
      static isTypeSupported(t) { return t === 'audio/webm;codecs=opus' || t === 'video/webm;codecs=vp9,opus'; }
      start(slice) { this.state = 'recording'; this.slice = slice; }
      stop() { this.state = 'inactive'; setTimeout(() => { this.ondataavailable({ data: new w.Blob([new Uint8Array([1, 2, 3, 4])], { type: this.mimeType }) }); this.onstop(); }, 0); }
    };
  }
  w.MediaStream = class { constructor(t) { this.t = t; } getTracks() { return this.t; } getAudioTracks() { return this.t.filter(x => x.kind === 'audio'); } };
  const no = name => Promise.reject(Object.assign(new Error('no'), { name }));
  Object.defineProperty(w.navigator, 'mediaDevices', { configurable: true, value: {
    getUserMedia: c => { log.asked.push(['mic', c]); return opts.deny ? no(opts.deny) : Promise.resolve(stream([track('audio')])); },
    getDisplayMedia: opts.noScreen ? undefined : c => { log.asked.push(['screen', c]); return Promise.resolve(stream([track('video'), track('audio')])); }
  } });
  return log;
}
const recSpec = (source, extra) => ({
  inputs: [Object.assign({ id: 'rec', label: 'Recording', type: 'record', source }, extra), { id: 'n', label: 'N', type: 'number', value: '1' }],
  compute: v => { const r = LM.recordingInput(v.rec); return { items: [{ label: 'Recording', value: r ? r.type + ', ' + r.size + ' bytes' : 'none' }] }; }
});

test('a microphone recorder shows a clear notice while recording and gives compute the recording, decoded', async () => {
  let log;
  const w = boot(recSpec('microphone'), null, null, x => { log = fakeRecording(x); fakeAudioDecoder(x); });
  const d = w.document, live = d.querySelector('.sa-rec-live'), title = d.title;
  assert.equal(live.hidden, true);
  assert.equal(d.querySelector('.sa-rec-stop').disabled, true);
  d.querySelector('.sa-rec-start').click();
  await settle(w, () => !live.hidden);
  assert.match(live.textContent, /^● Recording the microphone · 0:00 · press Stop to finish$/);
  assert.equal(live.getAttribute('role'), 'status');
  assert.equal(d.title, '● REC · ' + title);
  assert.equal(log.recorders[0].mimeType, 'audio/webm;codecs=opus');
  assert.equal(log.recorders[0].slice, 1000);
  d.querySelector('.sa-rec-stop').click();
  await settle(w, () => w.SmallRuntime.lastResult().items[0].value !== 'none');
  assert.equal(w.SmallRuntime.lastResult().items[0].value, 'audio/webm;codecs=opus, 4 bytes');
  const v = w.SmallRuntime.getValues().rec;
  assert.equal(v.source, 'microphone');
  assert.equal(v.audio.sampleRate, 48000);
  assert.deepEqual([...v.audio.channels[0]].map(x => Math.round(x * 255)), [1, 2, 3, 4]);
  assert.equal(live.hidden, true); assert.equal(d.title, title);
  assert.ok(log.tracks.every(t => t.stopped), 'the microphone is released');
  assert.equal(d.querySelector('.sa-rec-start').textContent, 'Record again');
  typeInto(w, 'n', '3');
  assert.deepEqual(stored(w), { n: '3' }, 'the recording is never saved');
  w.close();
});

test('a refused microphone, a browser without recording and Reset during a recording are handled', async () => {
  const w = boot(recSpec('microphone'), null, null, x => fakeRecording(x, { deny: 'NotAllowedError' }));
  w.document.querySelector('.sa-rec-start').click();
  await settle(w, () => w.document.querySelector('.sa-error'));
  assert.match(w.document.querySelector('.sa-error').textContent, /The microphone was not allowed\. Allow it for this page/);
  assert.equal(w.document.querySelector('.sa-rec-start').disabled, false, 'Start works again');
  w.close();
  const w2 = boot(recSpec('microphone'), null, null, x => fakeRecording(x, { noRecorder: true }));
  assert.equal(w2.document.querySelector('.sa-rec-start').disabled, true);
  assert.match(w2.document.querySelector('.sa-rec-status').textContent, /This browser cannot record/);
  w2.close();
  const w3 = boot(recSpec('screen'), null, null, x => fakeRecording(x, { noScreen: true }));
  assert.match(w3.document.querySelector('.sa-rec-status').textContent, /most phones and tablets do not allow it/);
  w3.close();
  let log;
  const w4 = boot(recSpec('microphone'), null, null, x => { log = fakeRecording(x); fakeAudioDecoder(x); });
  w4.document.querySelector('.sa-rec-start').click();
  await settle(w4, () => !w4.document.querySelector('.sa-rec-live').hidden);
  w4.SmallRuntime.reset();
  await new Promise(r => setTimeout(r, 50));
  assert.equal(w4.SmallRuntime.getValues().rec, '', 'a recording running at Reset is thrown away');
  assert.ok(log.tracks.every(t => t.stopped));
  w4.close();
});

test('a screen recorder can add the microphone and stops when sharing ends', async () => {
  let log;
  const w = boot(recSpec('screen', { micOption: true, options: () => ({ frameRate: 30 }) }), null, null, x => { log = fakeRecording(x); });
  const d = w.document;
  d.querySelector('.sa-rec-mic').checked = true;
  d.querySelector('.sa-rec-start').click();
  await settle(w, () => !d.querySelector('.sa-rec-live').hidden);
  assert.match(d.querySelector('.sa-rec-live').textContent, /Recording your screen/);
  assert.deepEqual(log.asked.map(a => a[0]), ['screen', 'mic']);
  assert.deepEqual(JSON.parse(JSON.stringify(log.asked[0][1])), { video: { frameRate: { ideal: 30 } }, audio: true });
  assert.equal(log.recorders[0].mimeType, 'video/webm;codecs=vp9,opus');
  log.tracks[0].dispatchEvent(new w.Event('ended')); // the browser's own "Stop sharing" button
  await settle(w, () => w.SmallRuntime.lastResult().items[0].value !== 'none');
  const v = w.SmallRuntime.getValues().rec;
  assert.equal(v.source, 'screen'); assert.equal(v.withMic, true); assert.equal(v.width, 1280); assert.equal(v.audio, null);
  assert.match(v.note, /Sharing was stopped/);
  w.close();
});

test('result files: a WAV made in the page, GIF bytes and a recorded blob, each with a preview and its size', async () => {
  let blob;
  const w = boot({ inputs: [{ id: 'n', label: 'N', type: 'number', value: '1' }], compute: () => ({ files: [
    { label: 'WAV', filename: 'clip.wav', wav: { sampleRate: 8000, channels: [new Float32Array([0, 0.5])] }, preview: 'audio' },
    { label: 'GIF', filename: 'my clip.gif', mime: 'image/gif', bytes: new Uint8Array([71, 73, 70]), preview: 'image' },
    { label: 'original WebM', filename: 'note.webm', blob, preview: 'video' }
  ], items: [{ label: 'A', value: 1 }] }) }, null, null, x => { x.URL.createObjectURL = () => 'blob:fake'; x.URL.revokeObjectURL = () => {}; blob = new x.Blob([new Uint8Array([1, 2, 3, 4])], { type: 'audio/webm' }); });
  const d = w.document;
  const buttons = [...d.querySelectorAll('.sa-file-download')];
  assert.deepEqual(buttons.map(b => b.textContent), ['Download WAV (48 bytes)', 'Download GIF (3 bytes)', 'Download original WebM (4 bytes)']); // 44 + 2 samples × 2 bytes
  assert.ok(d.querySelector('.sa-file audio.sa-media-player')); assert.ok(d.querySelector('.sa-file img.sa-file-img')); assert.ok(d.querySelector('.sa-file video'));
  const got = catchDownloads(w);
  buttons.forEach(b => b.click());
  assert.deepEqual(got.map(g => g.name), ['clip.wav', 'my-clip.gif', 'note.webm']);
  const wav = await bytesOf(w, got[0].blob);
  assert.equal(wav.subarray(0, 4).toString('latin1'), 'RIFF');
  assert.equal(wav.readInt16LE(46), 16384); // 0.5 × 32767 rounded
  assert.equal(got[2].blob, blob, 'the recording is offered exactly as recorded');
  w.close();
});

test('a microphone recording too long to decode in the page keeps the original and says why, without decoding', async () => {
  let clock = 1000000, decoded = 0;
  const w = boot(recSpec('microphone', { maxSeconds: 7200 }), null, null, x => {
    fakeRecording(x); fakeAudioDecoder(x);
    const D = x.OfflineAudioContext; x.OfflineAudioContext = class extends D { decodeAudioData(...a) { decoded++; return super.decodeAudioData(...a); } };
    x.Date.now = () => clock;
  });
  w.document.querySelector('.sa-rec-start').click();
  await settle(w, () => !w.document.querySelector('.sa-rec-live').hidden);
  clock += 1400 * 1000; // 23 min 20 s: 67.2 million samples at 48 kHz, over the 64 million limit
  w.document.querySelector('.sa-rec-stop').click();
  await settle(w, () => w.SmallRuntime.getValues().rec);
  const v = w.SmallRuntime.getValues().rec;
  assert.equal(v.duration, 1400);
  assert.equal(v.audio, null);
  assert.match(v.audioError, /longer than about 22 minutes, too long to turn into WAV in the browser/); // 64,000,000 ÷ 48,000 ÷ 60
  assert.equal(decoded, 0, 'the decoder is not even tried');
  w.close();
});

test('a button app says when a chosen video is ready, and grabs only when the button is pressed', async () => {
  let fake;
  const spec = Object.assign(frameSpec([1]), { button: 'Make it' });
  const w = boot(spec, null, null, x => { fake = fakeVideo(x, { width: 64, height: 36, duration: 3 }); });
  pickFile(w, 'clip', [1], 'a.mp4');
  await settle(w, () => w.document.querySelector('.sa-media-ready'));
  assert.equal(w.document.querySelector('.sa-media-ready').textContent, 'The video is ready. Press "Make it".');
  assert.deepEqual(fake.seeks, []);
  w.SmallRuntime.run();
  await settle(w, () => /^\d/.test(w.SmallRuntime.lastResult().items[0].value));
  assert.equal(w.SmallRuntime.lastResult().items[0].value, '10');
  w.close();
});

test('a value saved before its input became noSave is wiped from storage on load', () => {
  const spec = {
    inputs: [
      { id: 'pw', label: 'Password', type: 'text', value: 'example', noSave: true },
      { id: 'n', label: 'Count', type: 'number', value: '1' }
    ],
    compute: v => ({ items: [{ label: 'Echo', value: v.n }] })
  };
  const w = boot(spec, { pw: 'old secret', n: '4' });
  assert.deepEqual(stored(w), { n: '4' });
  assert.ok(!JSON.stringify(storageOf(w)).includes('old secret'));
  w.close();
});

test('the JWT decoder never keeps a token in this browser', () => {
  const jwt = require('../apps/jwt-decoder/logic.js');
  assert.equal(jwt.spec.inputs.find(i => i.id === 'token').noSave, true);
});

test('a rows input is a labelled group, and removing a row keeps keyboard focus in it', () => {
  const spec = {
    inputs: [{ id: 'items', label: 'Items', type: 'rows', columns: [{ id: 'name', label: 'Name' }], value: [] }],
    compute: v => ({ items: [{ label: 'Rows', value: v.items.length }] })
  };
  const w = boot(spec, { items: [{ name: 'A' }, { name: 'B' }] });
  const d = w.document;
  const group = d.querySelector('.sa-rows');
  assert.equal(group.getAttribute('role'), 'group');
  const label = d.getElementById(group.getAttribute('aria-labelledby'));
  assert.equal(label.textContent, 'Items');
  assert.equal(label.getAttribute('for'), null);
  d.querySelectorAll('tbody .sa-icon-btn')[1].click();   // remove the last row: focus moves to the row before it
  assert.equal(d.activeElement, d.querySelector('tbody .sa-icon-btn'));
  d.querySelector('tbody .sa-icon-btn').click();          // remove the only row left: focus moves to Add
  assert.ok(d.activeElement.classList.contains('sa-add-row'));
  w.close();
});
