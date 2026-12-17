const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');

test('check symbol worked by hand: PJJ123C in set B gives 55', () => {
  // 104 + 48×1 + 42×2 + 42×3 + 17×4 + 18×5 + 19×6 + 35×7 = 879; 879 mod 103 = 55
  const s = app.encode('PJJ123C');
  assert.deepEqual(s.map(x => x.value), [104, 48, 42, 42, 17, 18, 19, 35]);
  assert.equal(app.checksum(s.map(x => x.value)), 55);
});

test('digits use set C pairs; 1234 encodes as Start C, 12, 34, check 82 with the standard bar patterns', () => {
  const s = app.encode('1234');
  assert.deepEqual(s.map(x => x.value), [105, 12, 34]);
  // 105 + 12×1 + 34×2 = 185; 185 mod 103 = 82
  assert.equal(app.checksum([105, 12, 34]), 82);
  // Start C 211232, 12 = 112232, 34 = 131123, 82 = 121241, Stop 2331112 (Code 128 symbol table)
  assert.equal(app.widths(s).join(''), '211232' + '112232' + '131123' + '121241' + '2331112');
});

test('switches from B to C for a long digit run: AB12345678', () => {
  const s = app.encode('AB12345678');
  assert.deepEqual(s.map(x => x.value), [104, 33, 34, 99, 12, 34, 56, 78]);
  // 104 + 33 + 68 + 297 + 48 + 170 + 336 + 546 = 1602; 1602 mod 103 = 57
  assert.equal(app.checksum(s.map(x => x.value)), 57);
  assert.equal(app.encode('12345').length, 5, 'odd digit count still takes the shortest route (5 symbols)');
});

test('symbol table is consistent: 11 modules per symbol, even bar total, all different', () => {
  const P = app.PATTERNS;
  assert.equal(P.length, 107);
  assert.equal(new Set(P).size, 107);
  P.forEach((p, i) => {
    const d = p.split('').map(Number);
    assert.equal(d.reduce((a, b) => a + b, 0), i === 106 ? 13 : 11, `symbol ${i} width`);
    if (i < 106) assert.equal((d[0] + d[2] + d[4]) % 2, 0, `symbol ${i} bar parity`);
  });
});

test('compute gives size, check and an SVG sized in millimetres', () => {
  const r = app.spec.compute({ text: '1234', xmm: '0.5', hmm: '20', showText: true, output: 'svg' });
  // 4 symbols × 11 + stop 13 = 57 modules + 20 quiet = 77; 77 × 0.5 = 38.5 mm
  assert.equal(r.items[1].value, '38.5 mm wide × 25.0 mm tall, white margins included');
  assert.equal(r.items[2].value, '82');
  assert.equal(r.items[3].value, 'C (digit pairs, the most compact)');
  assert.match(r.text, /width="38.5mm"/);
  assert.match(r.text, />1234<\/text><\/svg>$/);
  const w = app.spec.compute({ text: 'A<&>', xmm: '0.33', hmm: '15', showText: true, output: 'svg' });
  assert.match(w.text, />A&lt;&amp;&gt;<\/text>/, 'text is escaped inside the SVG');
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => app.spec.compute({ text: '', xmm: '0.33', hmm: '15', output: 'svg' }), /Type the text/);
  assert.throws(() => app.spec.compute({ text: 'سلام', xmm: '0.33', hmm: '15', output: 'svg' }), /English letters/);
  assert.throws(() => app.spec.compute({ text: 'ABC', xmm: 'thin', hmm: '15', output: 'svg' }), /valid number/);
  assert.throws(() => app.spec.compute({ text: 'ABC', xmm: '0.33', hmm: '0', output: 'svg' }), /at least 3/);
  assert.throws(() => app.spec.compute({ text: 'A'.repeat(49), xmm: '0.33', hmm: '15', output: 'svg' }), /48 characters/);
  assert.throws(() => app.spec.compute({ text: ' ABC', xmm: '0.33', hmm: '15', output: 'svg' }), /spaces at the start/);
});

test('the preview is an svg result for the runtime to show as an image, not a style rule added to the page', () => {
  const r = app.spec.compute({ text: 'SKU-2027-00451', xmm: '0.33', hmm: '15', showText: true, output: 'widths' });
  assert.ok(r.svg.startsWith('<svg xmlns="http://www.w3.org/2000/svg"'));
  assert.equal(r.svgDownload, false);
  assert.equal(r.filename, undefined); // the widths view offers no file
});
