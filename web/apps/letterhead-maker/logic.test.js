const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const defaults = () => Object.assign(Object.fromEntries(app.spec.inputs.map(i => [i.id, i.value])), { date: '2027-03-01' });
const run = over => app.spec.compute(Object.assign(defaults(), over));

test('defaults by hand: 24-letter name fits at the 8 mm cap = 22.7 pt; footer wraps before the website (40 + 5 + 16 + 5 + 21 + 5 + 20 = 112 characters × 1.56 mm = 174.7 mm, over 174)', () => {
  const r = run({});
  assert.equal(r.items[0].value, 'A4 (210 × 297 mm), 18 mm side margins');
  assert.equal(r.items[1].value, '22.7 pt');
  assert.equal(r.items[2].value, '2 lines: 12-B Gulberg III, Lahore 54660, Pakistan  ·  +92 42 3576 1234  ·  info@noorinteriors.pk / www.noorinteriors.pk  ·  NTN 1234567-8');
  assert.match(r.text, /@page \{ size: A4; margin: 0; \}/);
  assert.match(r.text, /<p>1 March 2027<\/p>/);
  assert.match(r.text, /<p>Ayesha Malik<br>Director<\/p>/);
  assert.match(r.text, /background: #1e3a8a; color: #ffffff;/);
  assert.equal(r.filename, 'letterhead.html');
});

test('a long name shrinks to fit: 60 letters in 174 mm = 174 / 36 = 4.83 mm; Letter paper is 215.9 mm wide', () => {
  assert.equal(L2(app.nameSize('N'.repeat(60), 174)), 4.83);
  const r = run({ company: 'N'.repeat(60), paper: 'letter' });
  assert.equal(r.items[1].value, '14.2 pt'); // Letter text width 215.9 - 36 = 179.9 mm: 179.9 / 36 = 4.997 mm = 14.2 pt
  assert.match(r.text, /@page \{ size: letter; margin: 0; \}/);
  assert.match(r.text, /width: 215\.9mm/);
  function L2(n) { return Math.round(n * 100) / 100; }
});

test('text is escaped, a light accent gets dark band text, and blank date and signer are left out', () => {
  const r = run({ company: 'Ali & Sons <Pvt>', accent: '#facc15', date: '', signer: '', reg: '', website: '', email: '' });
  assert.match(r.text, /<div class="name">Ali &amp; Sons &lt;Pvt&gt;<\/div>/);
  assert.match(r.text, /background: #facc15; color: #111111;/);
  assert.ok(!r.text.includes('March'));
  assert.match(r.text, /<p>Regards,<\/p>\n<\/div>/);
  assert.equal(r.items[2].value, '1 line: 12-B Gulberg III, Lahore 54660, Pakistan  ·  +92 42 3576 1234');
  assert.deepEqual(app.footerLines(['a', 'b'], 174), ['a  ·  b']);
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => run({ company: '' }), /Enter the company name/);
  assert.throws(() => run({ company: 'x'.repeat(61) }), /under 60 characters/);
  assert.throws(() => run({ address: '', phone: '', email: '', website: '' }), /at least one way to reach you/);
  assert.throws(() => run({ phone: 'office' }), /phone with digits/);
  assert.throws(() => run({ email: 'info at x' }), /email like/);
  assert.throws(() => run({ accent: 'navy' }), /accent colour/);
  assert.throws(() => run({ date: '2027-02-29' }), /Letter date is not a real calendar date/);
  assert.throws(() => run({ paper: 'a5' }), /Choose a valid paper size/);
});
