const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, summarize, splitSentences } = require('./logic.js');
const run = o => spec.compute(Object.assign({ text: '', keep: '1', order: 'original', ignore: '' }, o));
const T = 'Solar panels cut electricity bills. My cat sleeps. Solar panels need sunlight.';

test('scores worked by hand: weight = count / 2, score = sum / sqrt(content words)', () => {
  // solar 2, panels 2 (weight 1); cut, electricity, bills, need, sunlight, cat, sleeps 1 (weight 0.5)
  const r = summarize(T, 1, []);
  assert.ok(Math.abs(r.sents[0].score - 3.5 / Math.sqrt(5)) < 1e-12); // 1.565
  assert.equal(r.sents[2].score, 1.5);                               // (1+1+.5+.5) / 2
  assert.ok(Math.abs(r.sents[1].score - 1 / Math.sqrt(2)) < 1e-12);   // "my" is a stop word
  assert.deepEqual(r.ranked.map(x => x.i), [0, 2, 1]);
});

test('keeps the top sentences in original order or by score', () => {
  const a = run({ text: T, keep: '2' });
  assert.equal(a.text, 'Solar panels cut electricity bills. Solar panels need sunlight.');
  assert.equal(a.items[0].value, '2 of 3');
  assert.equal(a.items[1].value, '12 → 9'); // 5 + 3 + 4 words, 5 + 4 kept
  assert.equal(a.items[2].value, '25%'); // 1 - 9/12
  const b = run({ text: 'Cat. Solar panels cut electricity bills. Solar panels need sunlight.', keep: '2', order: 'score' });
  assert.equal(b.text, 'Solar panels cut electricity bills.\nSolar panels need sunlight.');
  assert.deepEqual(b.table.rows[0].slice(0, 4), [1, '0.50', 3, '']); // cat: 0.5 / sqrt(1)
});

test('extra ignored words change the weights; ties keep the earlier sentence', () => {
  const r = summarize('Alpha beta. Gamma delta.', 1, []);
  assert.equal(r.ranked[0].i, 0);
  const t = run({ text: T, keep: '1', ignore: 'solar, panels' });
  assert.equal(t.text, 'Solar panels cut electricity bills.'); // 1.5/sqrt(3)=0.866 beats 1/sqrt(2)=0.707
  assert.equal(t.items[3].value, 'bills (1), cat (1), cut (1), electricity (1), need (1), sleeps (1), sunlight (1)');
});

test('sentence splitting keeps abbreviations and decimals together', () => {
  assert.deepEqual(splitSentences('Dr. Khan paid Rs 2.5 lakh. It was late!\n\nNew para'), ['Dr. Khan paid Rs 2.5 lakh.', 'It was late!', 'New para']);
});

test('refuses empty text, a single sentence and a bad count', () => {
  assert.throws(() => run({ text: '   ' }), /at least one sentence/);
  assert.throws(() => run({ text: 'Only one sentence here.' }), /only one sentence/);
  assert.throws(() => run({ text: T, keep: '0' }), /at least 1/);
  assert.throws(() => run({ text: T, keep: 'three' }), /valid number/);
  assert.throws(() => run({ text: T, order: 'random' }), /Choose how to order/);
  assert.match(run({ text: T, keep: '5' }).note, /nothing was left out/);
});
