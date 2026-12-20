const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const form = { text: 'a​b c', show: 'clean', keepJoiners: true };

test('finds a zero-width space and a no-break space with their positions', () => {
  const r = app.spec.compute(form);
  assert.equal(r.items[0].value, '2');
  assert.equal(r.text, 'ab c'); // ZWSP removed, NBSP turned into a space
  assert.deepEqual(r.table.rows, [[1, 2, 'U+200B', 'Zero-width space', 'removed'], [1, 4, 'U+00A0', 'No-break space', 'normal space']]);
});

test('marked copy, line and column on later lines, BOM and direction marks', () => {
  const r = app.spec.compute({ ...form, text: '﻿hello\nab‮c', show: 'marked' });
  assert.equal(r.text, '⟦BOM⟧hello\nab⟦RLO⟧c');
  assert.deepEqual(r.table.rows.map(x => [x[0], x[1], x[2]]), [[1, 1, 'U+FEFF'], [2, 3, 'U+202E']]);
  assert.equal(r.items[1].value, '2');
});

test('Urdu zero-width non-joiner is kept unless asked; emoji joiner too', () => {
  const urdu = 'کتاب‌یں';
  assert.equal(app.spec.compute({ ...form, text: urdu }).text, urdu);
  assert.equal(app.spec.compute({ ...form, text: urdu, keepJoiners: false }).text, 'کتابیں');
  const family = '👨‍👩‍👧';
  const r = app.spec.compute({ ...form, text: family });
  assert.equal(r.text, family);
  assert.equal(r.items[3].value, '2');
});

test('ordinary text, tabs and line breaks are clean; emoji and astral characters count as one column', () => {
  const r = app.spec.compute({ ...form, text: 'Tab\there\r\nnew line 😀' });
  assert.equal(r.items[0].value, '0');
  assert.match(r.note, /Nothing hidden/);
  const s = app.scan('😀​x', true);
  assert.equal(s.hits[0].col, 2);
  assert.equal(app.classify(0x7)[0], 'Control character');
  assert.equal(app.classify(0x41), null);
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => app.spec.compute({ ...form, text: '' }), /Paste some text/);
  assert.throws(() => app.spec.compute({ ...form, show: 'other' }), /Choose what to show/);
  assert.throws(() => app.spec.compute({ ...form, text: 'x'.repeat(2000001) }), /too long/);
});
