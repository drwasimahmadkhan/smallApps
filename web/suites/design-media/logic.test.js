const test = require('node:test');
const assert = require('node:assert/strict');
const T = require('./tools.js');
const A = require('./answer.js');
const Core = require('../../shared/suite-core.js');
const app = slug => require('../../apps/' + slug + '/logic.js');
const run = (slug, v) => app(slug).spec.compute(Object.assign(Core.defaults(app(slug).spec.inputs), v));
const tabs = T.tools.flatMap(t => t.tabs.map(x => ({ t, x, path: t.id + '/' + x.id })));

test('every Design & Media app is here, once, and in no other suite', () => {
  const here = Core.appsOf(T.tools), others = new Set(['money', 'health', 'text-writing', 'calculator-converter'].flatMap(id => Core.appsOf(require(`../${id}/tools.js`).tools)));
  const all = require('../../../catalog/ideas.json').ideas.filter(i => i.platform === 'web' && i.category === 'Design & Media').map(i => i.slug);
  assert.equal(all.length, 35); assert.equal(here.length, 35);
  assert.deepEqual(all.filter(s => !here.includes(s)), []);
  assert.deepEqual(here.filter(s => others.has(s)), []);
  assert.equal(T.tools.length, 13);
  assert.equal(tabs.length, 35); // one app on each tab, with all of its own options
  for (const { x, path } of tabs) { assert.equal(x.parts.length, 1, path); assert.equal(x.parts[0].name, app(x.parts[0].app).meta.name, path); }
});

test('the picture chosen once goes to the input each app reads it from, and that is the only input not shown', () => {
  const photo = tabs.filter(({ x }) => x.picture);
  assert.deepEqual(photo.map(p => p.path), ['resize/resize', 'resize/compress', 'resize/format', 'crop/crop', 'crop/profile', 'words/meme', 'words/watermark', 'words/thumbnail', 'layout/mockup',
    'exif/view', 'exif/remove', 'colour/pick', 'colour/blind', 'icons/favicon', 'ascii/picture']);
  for (const { x, path } of photo) {
    const inputs = app(x.parts[0].app).spec.inputs, given = inputs.filter(i => i.id === x.picture);
    assert.equal(given.length, 1, path);
    if (x.picture === 'img') assert.equal(given[0].type, 'image', path);
    else { assert.equal(x.picture, 'file', path); assert.equal(given[0].type, 'file', path); assert.equal(given[0].binary, true, path); }
    assert.equal(inputs.filter(i => i.type === 'image' || i.binary).length, 1, path + ': no other picture to choose');
  }
  // the collage takes nine photos, so it keeps its own boxes
  assert.equal(tabs.find(p => p.path === 'layout/collage').x.picture, undefined);
});

test('every app shows a result for its own example, with no picture yet', () => {
  for (const { x, path } of tabs) {
    const v = Core.defaults(app(x.parts[0].app).spec.inputs), r = app(x.parts[0].app).spec.compute(v);
    assert.ok(r && (r.items || r.image || r.svg || r.text), path);
  }
});

test('the search box: colours, worked out by hand', () => {
  // #777777: each channel 119/255 = 0.4667, linear ((0.4667 + 0.055) / 1.055)^2.4 = 0.1845; (1 + 0.05) / (0.1845 + 0.05) = 4.478, shown rounded down
  let a = A.answer('#777 on white');
  assert.equal(a.value, '4.47 : 1'); assert.match(a.extra, /^Fails AA/); assert.deepEqual(a.go, { path: 'colour/contrast', params: { fg: '#777777', bg: '#ffffff' } });
  assert.equal(A.answer('contrast 777 fff').value, '4.47 : 1');
  // #ffd700: 0.2126 × 1 + 0.7152 × 0.6796 = 0.6986; (0.6986 + 0.05) / (0 + 0.05) = 14.97
  assert.equal(A.answer('#000 vs #ffd700').value, '14.97 : 1');
  // 30 = 1e, 136 = 88, 229 = e5; lightness (229 + 30) / 2 / 255 = 51%, hue 60 × ((30 − 136) / 199 + 4) = 208
  a = A.answer('rgb(30, 136, 229)');
  assert.equal(a.value, '#1e88e5'); assert.equal(a.extra, 'hsl(208, 79%, 51%)');
  a = A.answer('#1e88e5');
  assert.equal(a.value, 'rgb(30, 136, 229)'); assert.deepEqual(a.go, { path: 'colour/palette', params: { base: '#1e88e5' } });
  // triadic: the hue turned by 120° and 240°, as the palette app does
  a = A.answer('palette #1e88e5');
  assert.equal(a.value, run('color-palette-generator', { base: '#1e88e5', harmony: 'triadic' }).items.map(i => i.value.split(/\s+·\s+/)[0]).join(' '));
  assert.equal(a.value.split(' ').length, 3); assert.match(a.value, /^#1e88e5 /);
  assert.equal(A.answer('#1e88e5 analogous').go.params.harmony, 'analogous');
  assert.equal(A.answer('rgb 300 1 1').kind, 'problem');
  assert.equal(A.answer('#zzz on white'), null);
});

test('the search box: sizes, shapes, icons and text art', () => {
  // 1920 / 120 = 16, 1080 / 120 = 9; 1920 × 1080 = 2,073,600 pixels
  let a = A.answer('1920x1080');
  assert.equal(a.value, '16:9'); assert.equal(a.extra, 'landscape, 2.07 megapixels'); assert.equal(a.go, null);
  assert.equal(A.answer('1080 x 1350 ratio').value, '4:5');
  assert.equal(A.answer('0x5').kind, 'problem');
  a = A.answer('instagram story size');
  assert.equal(a.value, '1,080 × 1,920 px'); assert.deepEqual(a.go, { path: 'crop/social', params: { target: 'ig-story' } });
  assert.equal(A.answer('youtube thumbnail size').value, '1,280 × 720 px');
  assert.equal(A.answer('size of a facebook cover').value, '820 × 312 px');
  assert.match(A.answer('instagram sizes').extra, /5 more for instagram/);
  assert.equal(A.answer('shoe size'), null); // a platform has to be named
  a = A.answer('placeholder 1200x628');
  assert.equal(a.value, '1,200 × 628 px'); assert.deepEqual(a.go, { path: 'backgrounds/placeholder', params: { width: '1200', height: '628' } });
  a = A.answer('heart icon');
  assert.equal(a.value, run('icon-search-open-icons', { query: 'heart' }).items[1].value); assert.deepEqual(a.go, { path: 'icons/find', params: { query: 'heart' } });
  assert.equal(A.answer('website icon'), null); // no icon is called that: the tools are found instead
  a = A.answer('ascii hello');
  assert.equal(a.value, '29 characters wide × 5 lines'); assert.deepEqual(a.go, { path: 'ascii/letters', params: { text: 'hello' } });
  assert.equal(A.answer('crop'), null);
});

test('the examples on the first page all answer, and every answer opens a tab that exists', () => {
  for (const x of T.EXAMPLES) {
    const a = A.answer(x);
    assert.ok(a && a.kind === 'text', x);
    if (a.go) {
      const [tool, sub] = a.go.path.split('/'), tab = T.tools.find(t => t.id === tool).tabs.find(y => y.id === sub);
      const ids = app(tab.parts[0].app).spec.inputs.map(i => i.id);
      for (const k of Object.keys(a.go.params)) assert.ok(ids.includes(k), `${x}: ${k}`);
    }
  }
});

test('finding a tool by a word', () => {
  const first = w => Core.search(T.tools, w)[0].path;
  assert.equal(first('gif'), 'video/gif');
  assert.equal(first('exif'), 'exif');
  assert.equal(first('watermark'), 'words/watermark');
  assert.equal(first('favicon'), 'icons/favicon');
  assert.equal(first('compress'), 'resize/compress');
  assert.equal(first('signature'), 'draw/sign');
});
