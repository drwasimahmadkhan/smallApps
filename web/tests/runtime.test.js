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
function boot(spec, saved, storage) {
  const dom = new JSDOM('<!doctype html><div id="app"></div>', { url: 'http://localhost/web/apps/fake/index.html', runScripts: 'outside-only', pretendToBeVisual: true });
  const w = dom.window;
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
