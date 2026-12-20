const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const run = (svg, o) => app.spec.compute(Object.assign({ svg, file: '', decimals: 'keep', comments: true, metadata: true, titles: false }, o));

test('removes the declaration, comments, metadata, editor attributes and the unused namespace (worked by hand)', () => {
  const src = '<?xml version="1.0"?>\n<!-- made by hand -->\n<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" viewBox="0 0 10 10">\n  <metadata><x/></metadata>\n  <rect x="1" y="1" width="8" height="8" inkscape:label="box"/>\n</svg>\n';
  const r = run(src);
  assert.equal(r.text, '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><rect x="1" y="1" width="8" height="8"/></svg>');
  const removed = Object.fromEntries(r.table.rows);
  assert.equal(removed.comments, 1);
  assert.equal(removed['XML declaration'], 1);
  assert.equal(removed['editor attributes'], 1);
  assert.equal(removed['unused namespace declarations'], 1);
  // counted by hand: 265 bytes in (22 + 22 + 122 + 28 + 64 + 7), 106 out (60 + 40 + 6): 159 saved, 60.0% smaller
  assert.equal(r.items[1].value, '265 bytes');
  assert.equal(r.items[0].value, '106 bytes (60.0% smaller)');
});

test('path data is shortened without changing it; rounding is optional', () => {
  assert.equal(app.minifyPath('M 10,10 L 20 20 L 30 10 Z m 5 5 l 1 1 1 1 z', null), 'M10 10 20 20 30 10Zm5 5 1 1 1 1z');
  assert.equal(app.minifyPath('M0.5 -0.5 C 1.25 0.75, 2.5 -1.5, 3 3', null), 'M.5-.5C1.25.75 2.5-1.5 3 3');
  assert.equal(app.minifyPath('M 1.234 5.678 A 10 10 0 0 1 20.004 19.996', 2), 'M1.23 5.68A10 10 0 0 1 20 20');
  assert.equal(app.minifyPath('M1.5.5l.3.3', null), 'M1.5.5l.3.3', 'packed numbers are read as 1.5 and .5');
  const r = run('<svg xmlns="http://www.w3.org/2000/svg"><polygon points="0.123, 1.987  2.5,3"/><circle cx="4.449" cy="5.551px" r="2"/></svg>', { decimals: '1' });
  assert.equal(r.text, '<svg xmlns="http://www.w3.org/2000/svg"><polygon points=".1 2 2.5 3"/><circle cx="4.4" cy="5.6px" r="2"/></svg>');
});

test('spaces inside <text> and xml:space="preserve" are kept; <title> stays unless asked', () => {
  const src = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 9 9">\n <title>Logo</title>\n <text x="1" y="5">Hello  <tspan>world</tspan> !</text>\n <g xml:space="preserve"> <text> a </text> </g>\n</svg>';
  const r = run(src);
  assert.equal(r.text, '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 9 9"><title>Logo</title><text x="1" y="5">Hello  <tspan>world</tspan> !</text><g xml:space="preserve"> <text> a </text> </g></svg>');
  const t = run(src, { titles: true });
  assert.ok(!t.text.includes('<title>'));
  const kept = run('<svg xmlns="http://www.w3.org/2000/svg"><!-- keep me --><path d="M0 0h1"/></svg>', { comments: false });
  assert.match(kept.text, /<!-- keep me -->/);
});

test('notes a missing viewBox or xmlns; xlink namespace stays while it is used', () => {
  const r = run('<svg xmlns:xlink="http://www.w3.org/1999/xlink" width="5" height="5"><use xlink:href="#a"/></svg>');
  assert.match(r.text, /xmlns:xlink=/);
  assert.match(r.note, /no viewBox/);
  assert.match(r.note, /no xmlns=/);
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => run(''), /Paste SVG code/);
  assert.throws(() => run('<html><body></body></html>'), /not an SVG file/);
  assert.throws(() => run('<svg><g></svg>'), /does not match the open <g>/);
  assert.throws(() => run('<svg><rect x=1/></svg>'), /attribute of <rect>.*broken/);
  assert.throws(() => run('<svg><path d="M0 0 X 5"/></svg>'), /command letter/);
  assert.throws(() => run('<svg><!-- never closed </svg>'), /never closed/);
  assert.throws(() => run('<svg/>', { decimals: '7' }), /Choose a valid rounding/);
});
