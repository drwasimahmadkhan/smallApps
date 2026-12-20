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
function boot(spec, saved) {
  const dom = new JSDOM('<!doctype html><div id="app"></div>', { url: 'http://localhost/web/apps/fake/index.html', runScripts: 'outside-only', pretendToBeVisual: true });
  const w = dom.window;
  if (saved) w.localStorage.setItem('smallapps:web:fake', JSON.stringify(saved));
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
