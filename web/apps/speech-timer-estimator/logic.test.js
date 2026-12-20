const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, countWords, countParagraphs, clock } = require('./logic.js');
const words = n => Array.from({ length: n }, () => 'word').join(' ');
const base = { script: words(260), pace: 'average', wpm: '140', pause: '0', target: '' };

test('260 words at 130 words a minute take exactly 2 minutes', () => {
  const r = spec.compute(base);
  assert.equal(r.items[0].value, '2:00 (min:sec)');
  assert.equal(r.items[1].value, '260');
  assert.deepEqual(r.table.rows[0], [100, '2:36']); // 260 / 100 = 2.6 min
});

test('pauses: three paragraphs add two pauses of 2 seconds', () => {
  const r = spec.compute({ ...base, script: words(100) + '\n\n' + words(100) + '\n' + words(60), pause: '2' });
  assert.equal(r.items[3].value, '3');
  assert.equal(r.items[0].value, '2:04 (min:sec)');
  assert.equal(r.items[4].value, '0:04');
});

test('own speed and a time limit: 300 words at 150 for 1.5 minutes = cut 75', () => {
  const r = spec.compute({ ...base, script: words(300), pace: 'custom', wpm: '150', target: '1.5' });
  assert.equal(r.items[0].value, '2:00 (min:sec)');
  assert.equal(r.items[1].value, 'Over: cut about 75 words (225 fit)');
  const under = spec.compute({ ...base, script: words(100), target: '1' });
  assert.equal(under.items[1].value, 'Under: room for about 30 more words');
});

test('defaults by hand: 34 words, 4 paragraphs, 15.7 s + 6 s of pauses = 0:22', () => {
  const s = 'Assalam-o-Alaikum and good morning, everyone.\nToday I will talk about saving electricity at home.\nSmall habits, like switching off fans in empty rooms, add up to real savings on the monthly bill.\nThank you.';
  assert.equal(countWords(s), 34);
  assert.equal(countParagraphs(s), 4);
  assert.equal(spec.compute({ ...base, script: s, pause: '2' }).items[0].value, '0:22 (min:sec)');
  assert.equal(countWords('آج میں بجلی کی بچت پر بات کروں گا'), 9);
  assert.equal(clock(3725), '1:02:05');
});

test('refuses empty scripts and impossible speeds or limits', () => {
  assert.throws(() => spec.compute({ ...base, script: ' ... ' }), /Paste your script/);
  assert.throws(() => spec.compute({ ...base, pace: 'custom', wpm: 'fast' }), /valid number for My own speed/);
  assert.throws(() => spec.compute({ ...base, pace: 'custom', wpm: '20' }), /at least 50/);
  assert.throws(() => spec.compute({ ...base, pause: '-1' }), /at least 0/);
  assert.throws(() => spec.compute({ ...base, target: '0' }), /greater than 0/);
  assert.throws(() => spec.compute({ ...base, pace: 'sprint' }), /Choose a speaking pace/);
});
