const test = require('node:test');
const assert = require('node:assert/strict');
const { analyse, spec } = require('./logic.js');

test('a strong list headline: 52 characters, 10 words, two power words and a number = 85', () => {
  const r = analyse('7 Simple Ways to Save Money on Your Electricity Bill');
  assert.equal(r.chars, 52);
  assert.equal(r.words, 10);
  assert.deepEqual(r.found, ['simple', 'save']);
  assert.deepEqual(r.parts, { length: 30, words: 20, power: 20, number: 10, hook: 0, style: 5 });
  assert.equal(r.score, 85);
});

test('a how-to headline gets the hook points; a two-word headline scores low', () => {
  const h = analyse('How to Pass the CSS Exam on Your First Try'); // 42 characters, 10 words
  assert.equal(h.score, 30 + 20 + 0 + 0 + 10 + 5);
  const s = analyse('Electricity bills'); // 17 characters: 23 short; 2 words: 4 short
  assert.deepEqual(s.parts, { length: 7, words: 4, power: 0, number: 0, hook: 0, style: 5 });
  assert.match(s.tips.join('; '), /add about 23 characters/);
});

test('shouting in capitals and !!! loses the style points', () => {
  const r = analyse('WHY YOU MUST READ THIS!!!'); // 25 characters, 5 words
  assert.deepEqual(r.parts, { length: 15, words: 16, power: 10, number: 0, hook: 10, style: 0 });
  assert.equal(r.score, 51);
  assert.ok(r.tips.includes('avoid ALL CAPS words and !! or ??'));
});

test('long headlines are flagged and your own power words count', () => {
  const long = analyse('The Complete and Utterly Definitive Beginner Guide to Growing Tomatoes at Home in Lahore Summers');
  assert.ok(long.chars > 60);
  assert.match(long.tips.join('; '), /may be cut off after about 60 characters/);
  assert.equal(long.parts.power, 25); // complete, definitive, beginner, guide: capped at 25
  assert.deepEqual(analyse('Budget plan for students', { extra: ['budget'] }).found, ['budget']);
});

test('form: picks the strongest of several headlines', () => {
  const r = spec.compute({ headlines: '7 Simple Ways to Save Money on Your Electricity Bill\nHow to Pass the CSS Exam on Your First Try\nElectricity bills', min: '40', max: '60', extra: '' });
  assert.equal(r.items[0].value, '7 Simple Ways to Save Money on Your Electricity Bill');
  assert.equal(r.items[1].value, '85 / 100');
  assert.deepEqual(r.table.rows.map(x => x[1]), [85, 65, 16]);
});

test('refuses empty input and impossible length ranges', () => {
  const base = { headlines: 'Hello world', min: '40', max: '60', extra: '' };
  assert.throws(() => spec.compute({ ...base, headlines: '\n  ' }), /at least one headline/);
  assert.throws(() => spec.compute({ ...base, min: '70' }), /must not be more than/);
  assert.throws(() => spec.compute({ ...base, max: 'sixty' }), /valid number for Ideal length to/);
  assert.throws(() => spec.compute({ ...base, min: '5' }), /at least 10/);
  assert.throws(() => spec.compute({ ...base, headlines: 'x'.repeat(301) }), /over 300 characters/);
});
