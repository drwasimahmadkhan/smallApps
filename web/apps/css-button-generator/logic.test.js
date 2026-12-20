const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const defaults = () => { const d = {}; app.spec.inputs.forEach(i => { d[i.id] = i.value; }); return d; };
const run = o => app.spec.compute(Object.assign(defaults(), o));

test('defaults: white on #1565c0 is 5.75:1 (worked by hand from WCAG luminance), hover is 10% darker #135bad', () => {
  // L(#1565c0) = 0.2126 × 0.00749 + 0.7152 × 0.13013 + 0.0722 × 0.52713 = 0.13272; (1.05) / (0.18272) = 5.75
  const r = run({});
  assert.equal(r.items[0].value, '5.75:1 (AA for normal text)');
  // 0x15, 0x65, 0xc0 × 0.9 = 18.9, 90.9, 172.8 → 19, 91, 173 = #135bad
  assert.match(r.items[1].value, /^#135bad /);
  assert.equal(r.items[2].value, 'about 47.2px (font size × 1.2 line height + padding + border)'); // 16 × 1.2 + 2 × 14
  assert.match(r.text, /^\.btn \{\n {2}display: inline-block;\n {2}padding: 14px 24px;/);
  assert.match(r.text, /\.btn:hover \{ background-color: #135bad; \}/);
  assert.match(r.text, /<button type="button" class="btn">Order now<\/button>$/);
});

test('low contrast, short buttons and pill shapes are flagged', () => {
  const r = run({ bg: '#1e88e5', py: '8' });
  // white on #1e88e5 is 3.68:1: below 4.5 for 16px text
  assert.equal(r.items[0].value, '3.68:1 (fails AA for normal text)');
  assert.match(r.note, /below the 4.5:1 WCAG AA minimum/);
  assert.match(r.note, /about 35px tall/); // 19.2 + 16
  const big = run({ bg: '#1e88e5', fs: '24' });
  assert.equal(big.items[0].value, '3.68:1 (AA for large text)', '24px counts as large text (3:1 minimum)');
  assert.equal(run({ radius: '999' }).items[3].value, 'pill (fully rounded ends)');
  assert.equal(run({ radius: '0' }).items[3].value, 'square corners');
});

test('border, negative hover (lighten) and text escaping', () => {
  const r = run({ bw: '2', bc: '#000', hover: '-50', bg: '#000000', label: 'Buy <now>' });
  assert.match(r.text, /border: 2px solid #000000;/);
  assert.match(r.text, /\.btn:hover \{ background-color: #808080; \}/); // halfway to white: 127.5 → 128
  assert.match(r.text, />Buy &lt;now&gt;<\/button>$/);
  assert.equal(app.cssString('A"b'), '"A\\000022b"');
  assert.equal(Math.round(app.contrast([0, 0, 0], [255, 255, 255])), 21);
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => run({ label: ' ' }), /Type the button text/);
  assert.throws(() => run({ cls: '1btn' }), /class name must start/);
  assert.throws(() => run({ bg: 'navy' }), /colour for the background/);
  assert.throws(() => run({ fs: '200' }), /at most 72/);
  assert.throws(() => run({ radius: '-4' }), /at least 0/);
  assert.throws(() => run({ py: 'ten' }), /valid number/);
});
