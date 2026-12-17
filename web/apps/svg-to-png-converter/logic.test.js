const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');

const NS = 'xmlns="http://www.w3.org/2000/svg"';
const run = (svg, over) => app.spec.compute(Object.assign({ svg, file: '', width: '', height: '', background: 'transparent', bgColor: '#ffffff' }, over));

test('the SVG\'s own size comes from width and height in any unit, or from the viewBox', () => {
  // 2in × 1in at 96 px per inch = 192 × 96; with no viewBox, one is added so the drawing scales.
  const a = run(`<svg ${NS} width="2in" height="1in"><rect width="192" height="96"/></svg>`);
  assert.equal(a.items[0].value, '192 × 96 pixels');
  assert.equal(a.items[1].value, '192 × 96 px (from its width and height)');
  assert.ok(a.rasterSvg.svg.startsWith(`<svg ${NS} viewBox="0 0 192 96" width="192" height="96">`));
  // A4: 210 mm × 297 mm = 793.70 × 1122.52 px. A height of 200 keeps the shape: width 200 × 793.70 / 1122.52 = 141.4 -> 141.
  const b = run(`<svg ${NS} width="210mm" height="297mm" viewBox="0 0 210 297"/>`, { height: '200' });
  assert.equal(b.items[0].value, '141 × 200 pixels');
  assert.equal(b.items[1].value, '793.7 × 1,122.52 px (from its width and height)');
  // viewBox only: 300 × 150; a width of 1000 gives a height of 500. 12pt = 16 px.
  assert.equal(run(`<svg ${NS} viewBox="0 0 300 150"></svg>`, { width: '1000' }).items[0].value, '1,000 × 500 pixels');
  assert.equal(app.length('12pt', 'width'), 16);
  // Width only plus a 2:1 viewBox: height 50 -> its own size 100 × 50.
  assert.equal(run(`<svg ${NS} width="100" viewBox="0 0 40 20"></svg>`).items[1].value, '100 × 50 px (from its width and the viewBox shape)');
});

test('the SVG to draw gets the new size, a namespace when missing, and keeps its content', () => {
  const r = run('<?xml version="1.0"?>\n<!-- logo -->\n<svg viewBox="0 0 24 24" width="24" height="24"><use xlink:href="#a"/><circle id="a" r="3"/></svg>', { width: '48' });
  assert.equal(r.rasterSvg.width, 48); assert.equal(r.rasterSvg.height, 48);
  assert.equal(r.rasterSvg.svg, `<svg ${NS} xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 24 24" width="48" height="48"><use xlink:href="#a"/><circle id="a" r="3"/></svg>`);
  assert.match(r.note, /namespace \(xmlns\) was missing/);
  assert.equal(r.items[4].value, '3');
  // A chosen file wins over the code box; white and custom backgrounds are passed to the browser.
  const f = run('not used', { file: `<svg ${NS} viewBox="0 0 10 10"/>`, background: 'custom', bgColor: '#123456' });
  assert.equal(f.items[3].value, 'the chosen file');
  assert.equal(f.rasterSvg.background, '#123456');
  assert.equal(run(`<svg ${NS} viewBox="0 0 10 10"/>`, { background: 'white' }).rasterSvg.background, '#ffffff');
  // Both sides given in another shape: centred with bands, or stretched when the SVG asks for it.
  assert.match(run(`<svg ${NS} viewBox="0 0 10 10"/>`, { width: '20', height: '10' }).note, /keeps its own shape and is centred/);
  assert.match(run(`<svg ${NS} viewBox="0 0 10 10" preserveAspectRatio="none"/>`, { width: '20', height: '10' }).note, /so it is stretched/);
});

test('scripts, event handlers, outside files and entity tricks are refused', () => {
  assert.throws(() => run(`<svg ${NS} viewBox="0 0 1 1"><script>alert(1)</script></svg>`), /contains a script/);
  assert.throws(() => run(`<svg ${NS} viewBox="0 0 1 1" onload="alert(1)"></svg>`), /event handler \(onload\)/);
  assert.throws(() => run(`<svg ${NS} viewBox="0 0 1 1"><image href="https://example.com/a.png"/></svg>`), /links to an outside file \(https:\/\/example\.com\/a\.png\)/);
  assert.throws(() => run(`<svg ${NS} viewBox="0 0 1 1"><rect style="fill:url('http://x.test/p.svg#g')"/></svg>`), /outside file \(http:\/\/x\.test/);
  assert.throws(() => run(`<svg ${NS} viewBox="0 0 1 1"><a href="javascript:alert(1)"><rect/></a></svg>`), /javascript: link/);
  assert.throws(() => run(`<svg ${NS} viewBox="0 0 1 1"><foreignObject><div/></foreignObject></svg>`), /<foreignObject>/);
  assert.throws(() => run(`<!DOCTYPE svg [<!ENTITY a "aaaa">]><svg ${NS} viewBox="0 0 1 1">&a;</svg>`), /entities/);
  // Links inside the file (#id), embedded images and ordinary links on <a> are fine.
  assert.doesNotThrow(() => run(`<svg ${NS} viewBox="0 0 1 1"><image href="data:image/png;base64,AAAA"/><rect fill="url(#g)"/><a href="https://example.com"><rect/></a></svg>`));
});

test('missing sizes, other code, cut-off code and sizes too big are refused with a friendly message', () => {
  assert.throws(() => run(''), /Paste SVG code or choose an \.svg file/);
  assert.throws(() => run('<html><body>hi</body></html>'), /This is not SVG code/);
  assert.throws(() => run(`<div><svg ${NS} viewBox="0 0 1 1"></svg></div>`), /Copy only the <svg>/);
  assert.throws(() => run(`<svg ${NS}><rect/></svg>`), /has no size/);
  assert.throws(() => run(`<svg ${NS} viewBox="0 0 10"></svg>`), /should be four numbers/);
  assert.throws(() => run(`<svg ${NS} viewBox="0 0 0 10"></svg>`), /greater than 0/);
  assert.throws(() => run(`<svg ${NS} width="10furlongs" height="2"></svg>`), /not a length this app reads/);
  assert.throws(() => run(`<svg ${NS} viewBox="0 0 10 10"><rect/>`), /looks cut off/);
  assert.throws(() => run(`<svg ${NS} viewBox="0 0 10 10"/>`, { width: 'big' }), /Enter a valid number for the width/);
  assert.throws(() => run(`<svg ${NS} viewBox="0 0 10 10"/>`, { width: '9000' }), /must be at most 8192/);
  assert.throws(() => run(`<svg ${NS} viewBox="0 0 10 1"/>`, { height: '1000' }), /10,000 × 1,000 pixels\. Keep each side to 8,192/);
  assert.throws(() => run(`<svg ${NS} viewBox="0 0 10 10"/>`, { width: '8000', height: '8000' }), /64\.0 megapixels\. The limit is 40/);
  assert.throws(() => run(`<svg ${NS} viewBox="0 0 10 10"/>`, { background: 'custom', bgColor: 'blue' }), /hex code/);
});
