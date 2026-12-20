const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, pick } = require('./logic.js');
const ask = o => Object.assign({ reuse: 'no', patent: 'no', network: 'no', style: 'short' }, o);
const run = o => spec.compute(Object.assign(ask(o), { holder: 'Ayesha Khan', year: '2026' }, o));

test('each need maps to the license choosealicense.com suggests for it', () => {
  assert.equal(pick(ask({})).id, 'MIT');
  assert.equal(pick(ask({ patent: 'yes' })).id, 'Apache-2.0');
  assert.equal(pick(ask({ style: 'endorse' })).id, 'BSD-3-Clause');
  assert.equal(pick(ask({ reuse: 'file' })).id, 'MPL-2.0');
  assert.equal(pick(ask({ reuse: 'library' })).id, 'LGPL-3.0-or-later');
  assert.equal(pick(ask({ reuse: 'all' })).id, 'GPL-3.0-or-later');
  assert.equal(pick(ask({ reuse: 'all', network: 'yes' })).id, 'AGPL-3.0-or-later');
  assert.equal(pick(ask({ reuse: 'none' })).id, 'Unlicense');
});

test('MIT output is the standard text with the holder and year filled in', () => {
  const r = run({});
  assert.equal(r.items[0].value, 'MIT License (MIT)');
  assert.ok(r.text.startsWith('MIT License\n\nCopyright (c) 2026 Ayesha Khan\n\nPermission is hereby granted, free of charge,'));
  assert.match(r.text, /The above copyright notice and this permission notice shall be included in all\ncopies or substantial portions of the Software\./);
  assert.match(r.text, /SPDX-License-Identifier: MIT/);
  assert.equal(r.filename, 'LICENSE');
});

test('comparison table marks the pick and states the patent and network facts', () => {
  const r = run({ reuse: 'all', network: 'yes' });
  const agpl = r.table.rows.find(x => x[0] === '► AGPL-3.0-or-later');
  assert.ok(agpl);
  assert.equal(agpl[5], 'Yes');
  assert.equal(r.table.rows.find(x => x[0] === 'MIT')[4], 'No explicit grant');
  assert.equal(r.table.rows.find(x => x[0] === 'Apache-2.0')[4], 'Yes');
  assert.equal(r.table.rows.length, 9);
  assert.match(run({ reuse: 'all' }).text, /SPDX-License-Identifier: GPL-3\.0-or-later\nCopyright \(c\) 2026 Ayesha Khan/);
  assert.doesNotMatch(run({ reuse: 'none' }).text, /Copyright/);
});

test('mismatched wishes are explained rather than hidden', () => {
  assert.match(pick(ask({ network: 'yes' })).why.join(' '), /cannot require hosted versions/);
  assert.match(pick(ask({ reuse: 'none', patent: 'yes' })).why.join(' '), /no explicit patent grant/);
});

test('refuses a missing holder, a bad year and unknown answers', () => {
  assert.throws(() => spec.compute(Object.assign(ask({}), { holder: '  ', year: '2026' })), /copyright holder/);
  assert.throws(() => spec.compute(Object.assign(ask({}), { holder: 'A', year: '26' })), /four digits/);
  assert.throws(() => spec.compute(Object.assign(ask({}), { holder: 'A', year: '1900' })), /at least 1970/);
  assert.throws(() => pick(ask({ reuse: 'constructor' })), /Choose an answer/);
});
