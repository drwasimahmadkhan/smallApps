const test = require('node:test');
const assert = require('node:assert/strict');
const { syllables, analyse, sentences, spec } = require('./logic.js');

test('syllables', () => {
  assert.equal(syllables('cat'), 1); assert.equal(syllables('happy'), 2); assert.equal(syllables('beautiful'), 3);
  assert.equal(syllables('organisation'), 5); assert.equal(syllables('make'), 1);
});
test('sentences split on end marks, not decimals', () => { assert.equal(sentences('One. Two! Three? four').length, 3); assert.equal(sentences('Pi is 3.14 today. Yes.').length, 2); });
test('Flesch by hand: 13 words, 2 sentences, 16 syllables', () => {
  // "The cat sat on the mat today. It was a very happy cat."
  // 13 words / 2 sentences = 6.5 wps; syllables: 11 one-syllable words + to-day, ve-ry, hap-py = 16
  const r = analyse('The cat sat on the mat today. It was a very happy cat.');
  assert.equal(r.words, 13); assert.equal(r.syl, 16);
  assert.ok(Math.abs(r.ease - 96.11) < 0.01); // 206.835 - 1.015 x 6.5 - 84.6 x 16/13
  assert.ok(Math.abs(r.grade - 1.47) < 0.01); // 0.39 x 6.5 + 11.8 x 16/13 - 15.59
});
test('easy beats hard', () => {
  const e = analyse('The cat sat. The dog ran. We had fun.');
  const h = analyse('Comprehensive organisational restructuring necessitates considerable deliberation.');
  assert.ok(e.ease > 90 && h.ease < 10);
});
test('audience verdict', () => {
  const hard = spec.compute({ text: 'Comprehensive organisational restructuring necessitates considerable deliberation.', audience: '60' });
  assert.equal(hard.items[8].value, 'Too hard: aim for 60+');
  assert.equal(spec.compute({ text: 'The cat sat. The dog ran. We had fun.', audience: '80' }).items[8].value, 'Easy enough');
});
test('too short or bad audience', () => {
  assert.throws(() => analyse('Hi'), /sentence/);
  assert.throws(() => spec.compute({ text: 'The cat sat on the mat.', audience: 'x' }), /valid number/);
});
test('re-audit: -ed, -es and silent e endings', () => {
  // wan-ted, nee-ded, jumped, played, a-greed, box-es, pa-ges, makes, u-ses
  assert.equal(syllables('wanted'), 2); assert.equal(syllables('needed'), 2); assert.equal(syllables('jumped'), 1);
  assert.equal(syllables('played'), 1); assert.equal(syllables('agreed'), 2); assert.equal(syllables('boxes'), 2);
  assert.equal(syllables('pages'), 2); assert.equal(syllables('makes'), 1); assert.equal(syllables('uses'), 2);
});
test('re-audit: a heading on its own paragraph is its own sentence; wrapped lines are not split', () => {
  assert.deepEqual(sentences('Introduction\n\nThe cat sat on the mat. It was\nhappy today.'), ['Introduction', 'The cat sat on the mat.', 'It was happy today.']);
});
test('re-audit: very easy text is clamped to ease 100 and grade 0', () => {
  // 5 words, 2 sentences, 6 syllables (quick-ly): ease = 206.835 - 1.015 x 2.5 - 84.6 x 1.2 = 102.78; grade = -0.46
  const r = analyse('Dogs bark. Cats run quickly.');
  assert.ok(Math.abs(r.ease - 102.7775) < 1e-9);
  const c = spec.compute({ text: 'Dogs bark. Cats run quickly.', audience: '60' });
  assert.match(c.items[0].value, /^100 · Very easy/);
  assert.equal(c.items[1].value, '0.0');
});
test('the e in -ile, -ole and -ule is silent, but -ble and -ple are a syllable', () => {
  const count = s => s.split(' ').map(syllables);
  assert.deepEqual(count('file files while whole smile rule sale'), [1, 1, 1, 1, 1, 1, 1]);
  assert.deepEqual(count('table tables people little simple'), [2, 2, 2, 2, 2]);
});
