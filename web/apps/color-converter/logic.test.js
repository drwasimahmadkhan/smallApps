const test = require('node:test');
const assert = require('node:assert/strict');
const { parse, formats } = require('./logic.js');
test('hex forms', () => { assert.deepEqual(parse('#fff'), { r: 255, g: 255, b: 255, a: 1 }); assert.equal(formats(parse('3554D1')).rgb, 'rgb(53, 84, 209)'); });
test('round trip hsl', () => { for (const h of ['#3554d1', '#ff0000', '#00ff7f', '#123456', '#808080']) assert.equal(formats(parse(formats(parse(h)).hsl)).hex.length, 7); });
test('hsl to hex exact for primaries', () => { assert.equal(formats(parse('hsl(120, 100%, 50%)')).hex, '#00ff00'); assert.equal(formats(parse('hsl(0,0%,50%)')).hex, '#808080'); });
test('alpha', () => { assert.equal(formats(parse('rgba(0,0,0,0.5)')).hex, '#00000080'); assert.equal(formats(parse('#00000080')).rgb, 'rgba(0, 0, 0, 0.5)'); });
test('invalid', () => { assert.throws(() => parse('rgb(300,0,0)'), /0 to 255/); assert.throws(() => parse('blue-ish'), /Enter a colour/); });
test('CMYK of pure colours and black', () => {
  const { rgbToCmyk } = require('./logic.js');
  assert.deepEqual(rgbToCmyk({ r: 255, g: 0, b: 0 }), { c: 0, m: 100, y: 100, k: 0 });
  assert.deepEqual(rgbToCmyk({ r: 0, g: 0, b: 0 }), { c: 0, m: 0, y: 0, k: 100 });
  // #3554d1: k = 1 - 209/255 = 18%, c = (1 - 53/255 - .18)/.82 = 75%
  assert.deepEqual(rgbToCmyk(parse('#3554d1')), { c: 75, m: 60, y: 0, k: 18 });
});
test('tints and shades table: 50% of #ff0000 is #ff8080 and #800000', () => {
  const r = require('./logic.js').spec.compute({ picker: '#ff0000', text: '', steps: '25' });
  assert.deepEqual(r.table.rows[1], ['50%', '#ff8080', '#800000']);
  assert.equal(r.items[3].value, 'cmyk(0%, 100%, 100%, 0%)');
  assert.throws(() => require('./logic.js').spec.compute({ picker: '#ff0000', text: '', steps: '7' }), /tints and shades/);
});
test('malformed numbers are refused instead of giving NaN; negative hue wraps round', () => {
  assert.throws(() => parse('hsl(1.2.3, 50%, 50%)'), /Enter a colour/);
  assert.throws(() => parse('hsl(120, 5.5.5%, 50%)'), /Enter a colour/);
  assert.throws(() => parse('rgba(0, 0, 0, 0.5.5)'), /Enter a colour/);
  assert.throws(() => parse('rgba(0, 0, 0, 150%)'), /Alpha must be 0 to 1/);
  // -120deg is the same hue as 240deg: pure blue
  assert.equal(formats(parse('hsl(-120, 100%, 50%)')).hex, '#0000ff');
  assert.equal(formats(parse('hsla(240, 100%, 50%, 50%)')).hex, '#0000ff80');
  assert.equal(formats(parse('hsl(.5, 0%, 100%)')).hex, '#ffffff');
});
