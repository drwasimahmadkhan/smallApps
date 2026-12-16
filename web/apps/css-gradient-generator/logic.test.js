const test = require('node:test');
const assert = require('node:assert/strict');
const { parseColor, parseDirection, parseStops, colorAt, gradientCss, cssColor, spec } = require('./logic.js');

test('colour formats', () => {
  assert.deepEqual(parseColor('#f00', 'c'), { r: 255, g: 0, b: 0, a: 1 });
  assert.deepEqual(parseColor('rgba(0, 128, 255, 0.5)', 'c'), { r: 0, g: 128, b: 255, a: 0.5 });
  assert.deepEqual(parseColor('rgb(0 0 0 / 25%)', 'c'), { r: 0, g: 0, b: 0, a: 0.25 });
  assert.deepEqual(parseColor('hsl(120, 100%, 25%)', 'c'), { r: 0, g: 128, b: 0, a: 1 }); // = CSS green #008000
  assert.equal(cssColor(parseColor('Purple', 'c')), '#800080');
  assert.equal(cssColor(parseColor('#00000080', 'c')), 'rgba(0, 0, 0, 0.502)'); // 128/255
});
test('two stops to right: middle is the average, #800080 for red→blue', () => {
  const stops = parseStops('red\nblue');
  assert.equal(gradientCss(parseDirection('to right'), stops, false), 'linear-gradient(to right, #ff0000 0%, #0000ff 100%)');
  assert.equal(cssColor(colorAt(stops, 50)), '#800080'); // 127.5 rounds to 128
  assert.equal(cssColor(colorAt(stops, 25)), '#bf0040'); // 191.25 and 63.75
});
test('missing positions are spread evenly; hard edges allowed', () => {
  assert.deepEqual(parseStops('red 0%\nwhite\nblack\nblue 90%').map(s => s.pos), [0, 30, 60, 90]);
  const hard = parseStops('red 50%\nblue 50%');
  assert.equal(cssColor(colorAt(hard, 49)), '#ff0000');
  assert.equal(cssColor(colorAt(hard, 51)), '#0000ff');
});
test('transparent fades interpolate in premultiplied colour (no grey band)', () => {
  const s = parseStops('red\ntransparent');
  assert.equal(cssColor(colorAt(s, 50)), 'rgba(255, 0, 0, 0.5)');
});
test('directions and defaults', () => {
  assert.equal(parseDirection('0.25turn').deg, 90);
  assert.equal(parseDirection('').css, '');
  const d = {}; spec.inputs.forEach(i => { d[i.id] = i.value; });
  const r = spec.compute(d);
  // Pakistan green #01411c to white, middle = (1+255)/2, (65+255)/2, (28+255)/2 = 128, 160, 141.5 -> #80a08e
  assert.equal(r.text, 'background: #80a08e;\nbackground: linear-gradient(135deg, #01411c 0%, #ffffff 100%);');
  assert.equal(r.items[1].value, '135° (top-left → bottom-right)');
  assert.equal(r.swatch, '#80a08e');
});
test('refuses bad input with friendly messages', () => {
  assert.throws(() => parseStops('red'), /at least two/);
  assert.throws(() => parseStops('red 60%\nblue 20%'), /must not go backwards/);
  assert.throws(() => parseStops('reddish\nblue'), /not a colour/);
  assert.throws(() => parseStops('red 120%\nblue'), /at most 100/);
  assert.throws(() => parseDirection('sideways'), /angle like 90/);
  assert.throws(() => parseColor('rgb(300, 0, 0)', 'c'), /out of range/);
});
test('re-audit: every CSS colour name works, and object keys are not colours', () => {
  assert.equal(cssColor(parseColor('rebeccapurple', 'c')), '#663399');
  assert.equal(cssColor(parseColor('DarkGreen', 'c')), '#006400');
  assert.equal(cssColor(parseColor('lightgoldenrodyellow', 'c')), '#fafad2');
  assert.throws(() => parseColor('constructor', 'c'), /not a colour/);
  assert.throws(() => parseColor('toString', 'c'), /not a colour/);
  assert.throws(() => parseDirection('constructor'), /angle like 90/);
});
test('re-audit: repeating gradients repeat the colour probe; px positions get a clear message', () => {
  // red 0% -> blue 20% repeating: 50% is 10% into the third repeat, halfway red->blue = #800080 (not blue)
  const r = spec.compute({ direction: '90deg', stops: 'red 0%\nblue 20%', kind: 'repeating', probe: '50', fallback: true });
  assert.equal(r.items[0].value, '#800080');
  assert.equal(spec.compute({ direction: '90deg', stops: 'red 0%\nblue 20%', kind: 'repeating', probe: '45', fallback: false }).items[0].value, '#bf0040');
  assert.throws(() => parseStops('red 10px\nblue'), /give the position in %/);
});
