const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const app = require('./logic.js');

const base = { query: 'arrow', pick: '', size: '48', stroke: '2', colour: '#1e293b', current: false, background: 'none' };

test('bundled set: 261 Feather 4.29.0 icons, unique names, every shape on the 24 x 24 grid, licence shipped', () => {
  assert.equal(app.ICONS.length, 261);
  assert.equal(new Set(app.ICONS.map(i => i.name)).size, 261);
  assert.equal(app.SET.version, '4.29.0');
  for (const ic of app.ICONS) {
    const b = app.bounds(ic);
    assert.ok(b.x0 >= 0 && b.y0 >= 0 && b.x1 <= 24 && b.y1 <= 24, `${ic.name} stays inside the grid`);
    assert.ok(ic.tags.length >= 1, `${ic.name} has search words`);
  }
  const licence = fs.readFileSync(path.join(__dirname, 'LICENSE-feather.txt'), 'utf8');
  assert.match(licence, /Copyright \(c\) 2013-2017 Cole Bemis/);
  assert.match(licence, /Permission is hereby granted, free of charge/);
});

test('SVG is built from the shapes: Feather "x" written out by hand', () => {
  const x = app.ICONS.find(i => i.name === 'x');
  assert.equal(app.buildSvg(x, 24, 2, '#ff0000'),
    '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#ff0000" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">' +
    '<line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>');
  const cal = app.ICONS.find(i => i.name === 'calendar');
  assert.match(app.buildSvg(cal, 32, 1.5, 'currentColor'), /^<svg [^>]*width="32" height="32"[^>]*stroke="currentColor" stroke-width="1.5"[^>]*><rect x="3" y="4" width="18" height="18" rx="2" ry="2"\/>/);
  // nothing but a colour code or currentColor can reach the stroke attribute
  assert.throws(() => app.buildSvg(x, 24, 2, '"><script>'), /hex code/);
});

test('path data is read strictly: relative steps become absolute, bad data is refused, arcs bend the right way', () => {
  // Feather "home": M3 9 l9-7 9 7 v11 -> (3,9) (12,2) (21,9) then down to y 20 (worked by hand)
  assert.deepEqual(app.parsePath('M3 9l9-7 9 7v11'), [{ cmd: 'M', args: [3, 9] }, { cmd: 'L', args: [12, 2] }, { cmd: 'L', args: [21, 9] }, { cmd: 'V', args: [20] }]);
  assert.throws(() => app.parsePath('M3 9 X'), /only hold SVG path commands/);
  assert.throws(() => app.parsePath('L3 9'), /must start with M/);
  assert.throws(() => app.parsePath('M3 9 a2 2 0 2 1 4 4'), /arc flag/);
  // half circle from (2,12) to (22,12), radius 10, sweep 1: passes over the top, through (12,2)
  const pts = app.pathPolylines('M2 12A10 10 0 0 1 22 12')[0];
  const top = Math.min(...pts.map(p => p[1]));
  assert.ok(Math.abs(top - 2) < 0.05, `top at y = ${top}`);
});

test('search by name and everyday words, best matches first', () => {
  assert.equal(app.search('arrow-up')[0].name, 'arrow-up');
  assert.deepEqual(app.search('trash').map(i => i.name), ['trash', 'trash-2']);
  const del = app.search('delete').map(i => i.name);
  for (const n of ['delete', 'trash', 'x', 'file-minus']) assert.ok(del.includes(n), `delete finds ${n}`);
  assert.equal(del[0], 'delete');
  assert.deepEqual(app.search('user plus').map(i => i.name), ['user-plus']);
  assert.ok(app.search('arrows').some(i => i.name === 'move'), 'plural word finds the singular tag');
  assert.equal(app.search('').length, 261);
  assert.equal(app.search('rain').map(i => i.name).includes('umbrella'), true);
});

test('compute: preview, PNG, code to copy and the list of matches', () => {
  const r = app.spec.compute(base);
  assert.equal(r.items[0].value, 'arrow-up (row 1 of 40 matches)');
  assert.equal(r.items[2].value, '48 × 48 px, stroke 2 on a 24-unit grid (4 px drawn)');
  assert.equal(r.rasterSvg.width, 48);
  assert.equal(r.rasterSvg.background, '');
  assert.equal(r.svgFilename, 'arrow-up.svg');
  assert.equal(r.table.rows.length, 40);
  assert.deepEqual(r.table.rows[0], [1, 'arrow-up', 'direction, up, north']);
  assert.match(r.note, /Feather Icons 4\.29\.0 by Cole Bemis, MIT licence/);
  const c = app.spec.compute({ ...base, query: 'home', current: true, background: 'white', size: '256', stroke: '1.5' });
  assert.equal(c.items[0].value, 'home (the only match)');
  assert.match(c.text, /stroke="currentColor"/);
  assert.match(c.svg, /stroke="#1e293b"/);
  assert.equal(c.rasterSvg.background, '#ffffff');
  assert.equal(c.items[2].value, '256 × 256 px, stroke 1.5 on a 24-unit grid (16 px drawn)');
  const byRow = app.spec.compute({ ...base, pick: '3' });
  assert.equal(byRow.svgFilename, 'arrow-left.svg');
  const byName = app.spec.compute({ ...base, pick: 'Heart' });
  assert.equal(byName.items[0].value, 'heart (picked by name)');
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => app.spec.compute({ ...base, query: 'qwertyuiop' }), /No icon matches "qwertyuiop"/);
  assert.throws(() => app.spec.compute({ ...base, pick: '41' }), /row number from 1 to 40/);
  assert.throws(() => app.spec.compute({ ...base, pick: 'no-such-icon' }), /no icon called/);
  assert.throws(() => app.spec.compute({ ...base, size: 'big' }), /valid number for Size/);
  assert.throws(() => app.spec.compute({ ...base, size: '4' }), /at least 8/);
  assert.throws(() => app.spec.compute({ ...base, size: '5000' }), /at most 1024/);
  assert.throws(() => app.spec.compute({ ...base, size: '12.5' }), /whole number/);
  assert.throws(() => app.spec.compute({ ...base, stroke: '9' }), /at most 4/);
  assert.throws(() => app.spec.compute({ ...base, colour: 'red' }), /hex code/);
  assert.throws(() => app.spec.compute({ ...base, background: 'pink' }), /Choose a valid PNG background/);
  assert.throws(() => app.spec.compute({ ...base, query: 'x'.repeat(61) }), /under 60 characters/);
});
