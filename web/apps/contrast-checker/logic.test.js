const test = require('node:test');
const assert = require('node:assert/strict');
const { ratio, rgb, suggest, spec } = require('./logic.js');
const run = (fg, bg, size) => spec.compute({ fg, bg, size: size || 'normal' });

test('WCAG formula: black on white is 21:1; #777 on white is 4.478:1; pure red on white is 3.998:1', () => {
  assert.ok(Math.abs(ratio(rgb('#000', 'a'), rgb('#fff', 'b')) - 21) < 1e-9);
  assert.ok(Math.abs(ratio(rgb('#777777', 'a'), rgb('#ffffff', 'b')) - 4.4781) < 1e-4);
  assert.ok(Math.abs(ratio(rgb('#ff0000', 'a'), rgb('#ffffff', 'b')) - 3.9985) < 1e-4);
});
test('defaults: #7a7a7a on white = 4.29:1, fails AA normal, nearest AA grey is #767676 (4.54:1)', () => {
  const r = run('#7a7a7a', '#ffffff');
  assert.equal(r.items[0].value, '4.29 : 1');
  assert.equal(r.items[2].value, 'Fail'); assert.equal(r.items[3].value, 'Pass');
  assert.equal(r.items[6].value, '#767676');
  assert.equal(r.items[7].value, '#595959');
});
test('ratio is rounded down so 4.478 shows as 4.47 (a fail), and large text passes AA at 3:1', () => {
  assert.equal(run('#777', '#fff').items[0].value, '4.47 : 1');
  assert.equal(run('#777', '#fff', 'large').items[1].value, 'Passes AA, fails AAA');
  assert.equal(run('#000', '#fff', 'large').items[1].value, 'Passes AA and AAA');
});
test('suggestions can go either way; mid-grey backgrounds may have no AAA option', () => {
  const s = suggest(rgb('#999999', 'a'), rgb('#ffffff', 'b'), 4.5);
  assert.ok(ratio(rgb(s, 'x'), rgb('#ffffff', 'b')) >= 4.5);
  const dark = suggest(rgb('#555555', 'a'), rgb('#000000', 'b'), 4.5); // must lighten on black
  assert.ok(rgb(dark, 'x')[0] > 0x55);
  assert.equal(suggest(rgb('#777777', 'a'), rgb('#808080', 'b'), 7), null);
});
test('invalid colours and sizes are refused', () => {
  assert.throws(() => rgb('red', 'Text colour'), /hex colour/);
  assert.throws(() => run('#12345', '#fff'), /Text colour must be/);
  assert.throws(() => run('#000', '', 'normal'), /Background colour is empty/);
  assert.throws(() => run('#000', '#fff', 'huge'), /normal or large/);
  assert.throws(() => run('#000', '#fff', 'constructor'), /normal or large/);
  assert.throws(() => run('#00000080', '#fff'), /hex colour/); // alpha is not supported
});
test('short and #-less hex are read the same; equal colours give 1:1 and a suggestion', () => {
  assert.deepEqual(rgb('abc', 'a'), [0xaa, 0xbb, 0xcc]);
  assert.deepEqual(rgb(' #FFF ', 'a'), [255, 255, 255]);
  const same = run('#808080', '#808080');
  assert.equal(same.items[0].value, '1.00 : 1');
  assert.match(same.items[6].value, /^#[0-9a-f]{6}$/);
});
