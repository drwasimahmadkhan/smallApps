const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const run = o => app.spec.compute(Object.assign({ tl: '10', tr: '10', br: '10', bl: '10', unit: 'px', w: '240', h: '140', color: '#26a69a' }, o));

test('shorthand uses the fewest values, the way CSS expands them', () => {
  assert.equal(run({}).items[0].value, 'border-radius: 10px;');
  assert.equal(run({ tr: '20', bl: '20' }).items[0].value, 'border-radius: 10px 20px;');
  assert.equal(run({ tr: '20', br: '30', bl: '20' }).items[0].value, 'border-radius: 10px 20px 30px;');
  assert.equal(run({ tr: '20', br: '30', bl: '40' }).items[0].value, 'border-radius: 10px 20px 30px 40px;');
  // only the top-left corner is elliptical: horizontal all 10, vertical 20 10 10 10 → three values (top-right = bottom-left)
  assert.equal(run({ tl: '10/20' }).items[0].value, 'border-radius: 10px / 20px 10px 10px;');
  assert.equal(run({ tl: '0', tr: '0', br: '0', bl: '0' }).items[1].value, 'Rectangle with square corners');
});

test('corners that overlap are scaled down together (CSS rule): 50px corners on a 100 × 50 box draw at 25px', () => {
  // sides: top 100 / (50 + 50) = 1, left 50 / (50 + 50) = 0.5 → factor 0.5
  const r = run({ tl: '50', tr: '50', br: '50', bl: '50', w: '100', h: '50' });
  assert.equal(r.items[2].value, '25px · 25px · 25px · 25px');
  assert.match(r.items[3].value, /shrinks all of them to 50.0%/);
  assert.equal(r.items[1].value, 'Pill (fully rounded ends)');
  assert.equal(run({ w: '240', h: '140' }).items[3].value, 'none needed: the corners fit');
});

test('percent corners follow the box: 50% gives a circle on a square and an ellipse on a rectangle', () => {
  const c = run({ tl: '50', tr: '50', br: '50', bl: '50', unit: '%', w: '120', h: '120' });
  assert.equal(c.items[0].value, 'border-radius: 50%;');
  assert.equal(c.items[1].value, 'Circle');
  const e = run({ tl: '50', tr: '50', br: '50', bl: '50', unit: '%', w: '200', h: '100' });
  assert.equal(e.items[1].value, 'Ellipse');
  assert.equal(e.items[2].value, '100px / 50px · 100px / 50px · 100px / 50px · 100px / 50px');
  assert.match(e.text, /border-top-left-radius: 50%;/);
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => run({ tl: 'big' }), /valid number for Top left/);
  assert.throws(() => run({ tr: '-5' }), /at least 0/);
  assert.throws(() => run({ br: '1 2 3' }), /horizontal\/vertical/);
  assert.throws(() => run({ bl: '10%' }), /choose "Percent"/);
  assert.throws(() => run({ w: '0' }), /at least 1/);
  assert.throws(() => run({ unit: 'em' }), /Choose a valid unit/);
});
