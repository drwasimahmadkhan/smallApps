const test = require('node:test');
const assert = require('node:assert/strict');
const { parseLayers, layerCss, reach, tailwind, spec, parseColor } = require('./logic.js');
const md = [{ x: '0', y: '4', blur: '6', spread: '-1', color: '#000000', opacity: '10', inset: 'no' }, { x: '0', y: '2', blur: '4', spread: '-2', color: '#000000', opacity: '10', inset: 'no' }];
const form = { preset: 'custom', layers: md, unit: 'px', tailwind: false };

test('layers become the CSS value; zero without a unit', () => {
  const l = parseLayers(md, 'px');
  assert.equal(layerCss(l[0], 'px'), '0 4px 6px -1px rgba(0, 0, 0, 0.1)');
  assert.equal(layerCss(parseLayers([{ x: '2', y: '2', blur: '0', spread: '0', color: '#ff0000', opacity: '', inset: 'yes' }], 'px')[0], 'px'), 'inset 2px 2px 0 0 #ff0000');
});
test('opacity multiplies the colour alpha', () => {
  const l = parseLayers([{ x: '0', y: '0', blur: '8', spread: '0', color: 'rgba(0,0,0,0.5)', opacity: '50', inset: 'no' }], 'px');
  assert.equal(l[0].color.a, 0.25);
});
test('reach outside the box, worked by hand', () => {
  // layer 1: top -1+6-4=1, right -1+6+0=5, bottom -1+6+4=9, left 5; layer 2: 0, 2, 4, 2 -> max
  assert.deepEqual(reach(parseLayers(md, 'px')), { top: 1, right: 5, bottom: 9, left: 5 });
  // offset 10px right with no blur reaches right 10, left 0 (never negative)
  assert.deepEqual(reach(parseLayers([{ x: '10', y: '0', blur: '0', spread: '0', color: '#000', opacity: '', inset: 'no' }], 'px')), { top: 0, right: 10, bottom: 0, left: 0 });
  // inset layers stay inside
  assert.deepEqual(reach(parseLayers([{ x: '0', y: '5', blur: '5', spread: '5', color: '#000', inset: 'yes' }], 'px')), { top: 0, right: 0, bottom: 0, left: 0 });
});
test('defaults and Tailwind class', () => {
  const d = {}; spec.inputs.forEach(i => { d[i.id] = i.value; });
  const r = spec.compute({ ...d, tailwind: true });
  assert.equal(r.text, 'box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1),\n            0 2px 4px -2px rgba(0, 0, 0, 0.1);\n\n/* Tailwind */\nshadow-[0_4px_6px_-1px_rgba(0,0,0,0.1),0_2px_4px_-2px_rgba(0,0,0,0.1)]');
  assert.equal(r.items[0].value, 'top 1px, right 5px, bottom 9px, left 5px');
  assert.equal(spec.compute({ ...form, preset: 'inset' }).items[1].value, '1 (1 inset)');
});
test('refuses bad input with friendly messages', () => {
  assert.throws(() => parseLayers([{ x: '0', y: '0', blur: '-3', color: '#000' }], 'px'), /blur must be at least 0/);
  assert.throws(() => parseLayers([{ x: 'abc', y: '0', blur: '3', color: '#000' }], 'px'), /valid number/);
  assert.throws(() => parseLayers([{ x: '0', y: '0', blur: '3', color: '#00g' }], 'px'), /not a colour/);
  assert.throws(() => parseLayers([{ x: '0', y: '0', blur: '3', color: '#000', opacity: '150' }], 'px'), /at most 100/);
  assert.throws(() => parseLayers([{ x: '', y: '', blur: '', spread: '', color: '', opacity: '' }], 'px'), /at least one shadow layer/);
  assert.throws(() => spec.compute({ ...form, unit: 'cm' }), /Choose a unit/);
});
test('rem and em values are capped at 50; px at 1000', () => {
  assert.throws(() => parseLayers([{ x: '60', y: '0', blur: '1', color: '#000' }], 'em'), /at most 50/);
  assert.equal(layerCss(parseLayers([{ x: '0.5', y: '1', blur: '2', spread: '', color: '#000', opacity: '25' }], 'rem')[0], 'rem'), '0.5rem 1rem 2rem 0 rgba(0, 0, 0, 0.25)');
  assert.throws(() => parseLayers([{ x: '0x10', y: '0', blur: '1', color: '#000' }], 'px'), /valid number/);
});
test('colour formats worked by hand', () => {
  // hsl(120, 100%, 25%): chroma = (1 - |2*0.25 - 1|) * 1 = 0.5, green = 0.25 + 0.25 = 0.5 -> 127.5 -> 128 (CSS "green" #008000)
  assert.deepEqual(parseColor('hsl(120deg 100% 25%)', 'C'), { r: 0, g: 128, b: 0, a: 1 });
  assert.deepEqual(parseColor('hsl(-120, 100%, 50%)', 'C'), { r: 0, g: 0, b: 255, a: 1 }); // -120 = 240 = blue
  assert.deepEqual(parseColor('rgb(100% 0% 0% / 50%)', 'C'), { r: 255, g: 0, b: 0, a: 0.5 });
  assert.equal(parseColor('#0008', 'C').a, 0.533); // 0x88 = 136, 136 / 255 = 0.533
  assert.throws(() => parseColor('rgb(10deg, 0, 0)', 'C'), /not a colour/);
});
test('a value typed with the chosen unit is accepted, another unit is refused', () => {
  assert.equal(layerCss(parseLayers([{ x: '2px', y: '4px', blur: '6', spread: '', color: '#000', opacity: '' }], 'px')[0], 'px'), '2px 4px 6px 0 #000000');
  assert.throws(() => parseLayers([{ x: '2rem', y: '0', blur: '1', color: '#000' }], 'px'), /valid number/);
  // a fully transparent layer adds no reach
  assert.deepEqual(reach(parseLayers([{ x: '0', y: '9', blur: '9', spread: '0', color: '#000', opacity: '0' }], 'px')), { top: 0, right: 0, bottom: 0, left: 0 });
});
