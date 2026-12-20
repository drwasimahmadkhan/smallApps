const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const hexes = (base, h) => app.palette(app.parseHex(base), h).map(c => app.hex(c.rgb));
const run = o => app.spec.compute(Object.assign({ base: '#1e88e5', harmony: 'triadic', format: 'css', prefix: 'brand' }, o));

test('pure red on the colour wheel, worked by hand', () => {
  assert.deepEqual(hexes('#ff0000', 'complementary'), ['#ff0000', '#00ffff']);
  assert.deepEqual(hexes('#ff0000', 'triadic'), ['#ff0000', '#00ff00', '#0000ff']);
  // hue 330 = rgb(255, 0, 127.5) and hue 30 = rgb(255, 127.5, 0), rounded half up to 128 = 0x80
  assert.deepEqual(hexes('#ff0000', 'analogous'), ['#ff0080', '#ff0000', '#ff8000']);
  assert.deepEqual(hexes('#ff0000', 'square'), ['#ff0000', '#80ff00', '#00ffff', '#8000ff']);
  // lightness 20%, 35%, 50%, 65%, 80% of red: 102 = 0x66, 178.5 → 0xb3, base, 76.5 → 0x4d, 153 = 0x99
  assert.deepEqual(hexes('#f00', 'mono'), ['#660000', '#b30000', '#ff0000', '#ff4d4d', '#ff9999']);
});

test('a triadic turn of 120° swaps the RGB channels: #1e88e5 → #e51e88 → #88e51e', () => {
  const r = run({});
  assert.deepEqual(r.items.map(i => i.value.slice(0, 7)), ['#1e88e5', '#e51e88', '#88e51e']);
  assert.equal(r.items[0].value, '#1e88e5  ·  rgb(30, 136, 229)  ·  hsl(208, 79%, 51%)');
  assert.equal(r.text, ':root {\n  --brand-1: #1e88e5;\n  --brand-2: #e51e88;\n  --brand-3: #88e51e;\n}');
  assert.equal(r.swatch, '#1e88e5');
});

test('WCAG contrast matches known reference pairs', () => {
  assert.equal(app.contrast([0, 0, 0], [255, 255, 255]), 21);
  assert.equal(Math.round(app.contrast([0x77, 0x77, 0x77], [255, 255, 255]) * 100) / 100, 4.48); // #777 on white, the classic 4.48:1
  const r = run({ base: '#ff0000', harmony: 'complementary' });
  // red: luminance 0.2126 → with white 1.05 / 0.2626 = 4.00, with black 0.2626 / 0.05 = 5.25
  assert.deepEqual(r.table.rows[0], [1, '#ff0000', 'black', '4.00:1', '5.25:1', 'AA']);
});

test('other formats: SCSS, JSON and an SVG sheet to download', () => {
  assert.equal(run({ format: 'scss', harmony: 'complementary', base: '#ff0000' }).text, '$brand-1: #ff0000;\n$brand-2: #00ffff;');
  assert.deepEqual(JSON.parse(run({ format: 'json', prefix: 'c', harmony: 'complementary', base: '#000' }).text), { 'c-1': '#000000', 'c-2': '#000000' });
  const s = run({ format: 'svg' });
  assert.equal(s.filename, 'palette.svg');
  assert.match(s.text, /^<svg xmlns="http:\/\/www.w3.org\/2000\/svg" width="360"/);
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => run({ base: 'blue' }), /hex code like #1e88e5/);
  assert.throws(() => run({ base: '#12345' }), /hex code/);
  assert.throws(() => run({ harmony: 'rainbow' }), /Choose a valid palette type/);
  assert.throws(() => run({ prefix: '1st colour' }), /start with a letter/);
  assert.throws(() => run({ format: 'pdf' }), /Choose a valid output format/);
});
