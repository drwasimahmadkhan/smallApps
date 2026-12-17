const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../../shared/lib.js');
const app = require('./logic.js');

const line = { width: 600, height: 220, strokes: [{ color: '#000000', size: 4, points: [[100, 100], [300, 100]] }] };
const run = over => app.spec.compute(Object.assign({ pad: line, background: 'transparent', width: '224', margin: '10' }, over));
const alpha = (im, x, y) => im.data[(y * im.width + x) * 4 + 3];

test('trims to the ink with the margin: a 200-pixel line with pen 4 becomes a 224 × 24 PNG', () => {
  // Ink box: x 98 to 302, y 98 to 102 (pen 4 adds 2 each side) = 204 × 4.
  // 224 wide with a 10 margin leaves 204 for the ink: scale 1, height 4 + 2 × 10 = 24, the line at y = 12, x 12 to 212.
  const r = run({});
  assert.equal(r.image.width, 224); assert.equal(r.image.height, 24);
  assert.equal(r.items[0].value, '224 × 24 pixels');
  assert.equal(r.items[1].value, '204 × 4 pixels, 1 stroke');
  assert.equal(alpha(r.image, 100, 11), 255); // pixel centre 11.5 is 0.5 from the line: inside the pen
  assert.equal(alpha(r.image, 100, 13), 255); // 1.5 away: 2 + 0.5 - 1.5 = 1, still fully inked
  assert.equal(alpha(r.image, 100, 14), 0);   // 2.5 away: outside
  assert.equal(alpha(r.image, 0, 0), 0);      // transparent margin
  assert.equal(alpha(r.image, 11, 12), 255);  // round cap reaches 2 past the end at x = 12
  assert.match(r.svg, /width="224" height="24" viewBox="0 0 224 24"/);
  assert.ok(r.svg.includes('<path d="M12 12L212 12" stroke="#000000" stroke-width="4"/>'));
  assert.ok(!r.svg.includes('<rect'));
});

test('a wider PNG redraws the strokes larger; white background fills the margin', () => {
  // 418 wide with a 5 margin: (418 - 10) / 204 = 2× ; height 4 × 2 + 10 = 18; the line at y = 100 × 2 - 191 = 9, x 9 to 409, pen 8.
  const r = run({ width: '418', margin: '5', background: 'white' });
  assert.equal(r.image.width, 418); assert.equal(r.image.height, 18);
  assert.ok(r.svg.includes('<path d="M9 9L409 9" stroke="#000000" stroke-width="8"/>'));
  assert.ok(r.svg.includes('<rect width="418" height="18" fill="#ffffff"/>'));
  assert.deepEqual(L.imagePixel(r.image, 0, 0), [255, 255, 255, 255]);
  assert.deepEqual(L.imagePixel(r.image, 200, 9), [0, 0, 0, 255]);
  assert.equal(r.items[2].value, '2× (pen lines grow with it)');
  // A single tap is a dot: a zero-length path with round caps. Ink box 48.5 to 51.5 by 58.5 to 61.5 (3 × 3);
  // 53 wide with a 25 margin keeps scale 1 and puts the dot at 25 + 1.5 = 26.5 on both axes.
  const dot = run({ pad: { width: 600, height: 220, strokes: [{ color: '#1f3a93', size: 3, points: [[50, 60]] }] }, width: '53', margin: '25' });
  assert.ok(dot.svg.includes('<path d="M26.5 26.5L26.5 26.5" stroke="#1f3a93" stroke-width="3"/>'));
  assert.equal(dot.image.height, 53);
});

test('an empty pad asks for a signature instead of failing, and says what a drawn signature is', () => {
  for (const pad of ['', { width: 600, height: 220, strokes: [] }]) {
    const r = run({ pad });
    assert.equal(r.items[0].value, 'Sign in the box above');
    assert.equal(r.image, undefined);
    assert.match(r.note, /only a picture of your signature/);
  }
});

test('bad settings and broken drawings are refused with a friendly message', () => {
  assert.throws(() => run({ width: 'wide' }), /Enter a valid number for the PNG width/);
  assert.throws(() => run({ width: '20' }), /must be at least 50/);
  assert.throws(() => run({ width: '100', margin: '50' }), /more than twice the margin \(100 pixels\)/);
  assert.throws(() => run({ margin: '-1' }), /must be at least 0/);
  // A tall, thin mark: ink 4 × 204 (a vertical line with pen 4). At 600 wide with a 10 margin the scale would be
  // 580 / 4 = 145 and the height 204 × 145 + 20 = 29,600 pixels, so it is refused; the widest that fits 4,000 tall is
  // (4000 - 20) × 4 / 204 + 20 = 98.
  const tall = { width: 600, height: 220, strokes: [{ color: '#000000', size: 4, points: [[100, 10], [100, 210]] }] };
  assert.throws(() => run({ pad: tall, width: '600' }), /29,600 pixels tall\. Choose a PNG width of at most 98/);
  assert.equal(run({ pad: tall, width: '98' }).image.height, 3998); // scale (98 - 20) / 4 = 19.5: 204 × 19.5 + 20
  assert.throws(() => run({ background: 'pink' }), /Choose a valid background/);
  assert.throws(() => run({ pad: { width: 600, height: 220, strokes: [{ color: 'black', size: 3, points: [[1, 1]] }] } }), /Could not read the signature/);
  assert.throws(() => run({ pad: { width: 600, height: 220, strokes: [{ color: '#000000', size: 3, erase: true, points: [[1, 1]] }] } }), /no eraser/);
  // The SVG holds only numbers and checked colours: text in a stroke can never reach it.
  assert.throws(() => run({ pad: { width: 600, height: 220, strokes: [{ color: '#000000"/><script>', size: 3, points: [[1, 1]] }] } }), /Could not read/);
});
