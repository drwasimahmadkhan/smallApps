const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const form = { text: 'The cat and the hat. And THE bat!', skipCommon: false, skipNumbers: true, matchCase: false, minLen: '1', ignore: '', top: '100' };

test('defaults counted by hand: the 3, and 2, bat/cat/hat 1 each out of 8 words', () => {
  const r = app.spec.compute(form);
  assert.equal(r.items[0].value, 'the (3 times)');
  assert.equal(r.items[1].value, '8');
  assert.equal(r.items[2].value, '5');
  assert.equal(r.items[3].value, '3');
  assert.equal(r.items[4].value, '62.5%'); // 5 / 8
  assert.deepEqual(r.table.rows[0], [1, 'the', 3, '37.50%', '37.5%']);
  assert.deepEqual(r.table.rows[1], [2, 'and', 2, '25.00%', '62.5%']);
  // Ties share a rank (1, 2, 3, 3, 3) and are listed A to Z.
  assert.deepEqual(r.table.rows.slice(2).map(x => [x[0], x[1]]), [[3, 'bat'], [3, 'cat'], [3, 'hat']]);
  assert.equal(r.table.rows[4][4], '100.0%');
});

test('case-sensitive, common words and own ignore list', () => {
  const cs = app.spec.compute({ ...form, matchCase: true });
  assert.equal(cs.items[2].value, '8'); // The, the, THE, And, and, cat, hat, bat all differ
  const common = app.spec.compute({ ...form, skipCommon: true });
  assert.equal(common.items[1].value, '3'); // only cat, hat, bat remain
  const own = app.spec.compute({ ...form, ignore: 'cat, Hat' });
  assert.equal(own.items[1].value, '6');
});

test('numbers, short words, apostrophes and Urdu', () => {
  assert.deepEqual(app.tokens("Don’t stop: it's 2024"), ["Don't", 'stop', "it's", '2024']);
  const r = app.spec.compute({ ...form, text: 'I go to Lahore in 2024 and 2025 to go', minLen: '3' });
  assert.equal(r.items[1].value, '2'); // Lahore, and (numbers and 1-2 letter words ignored)
  const n = app.spec.compute({ ...form, text: '7 7 7 up', skipNumbers: false });
  assert.equal(n.items[0].value, '7 (3 times)');
  const ur = app.spec.compute({ ...form, text: 'پاکستان زندہ باد، پاکستان' });
  assert.equal(ur.items[0].value, 'پاکستان (2 times)');
});

test('top 25 shows 25 rows of a longer list', () => {
  const words = Array.from({ length: 40 }, (_, i) => 'w' + String.fromCharCode(97 + (i % 26)) + Math.floor(i / 26)).join(' ');
  const r = app.spec.compute({ ...form, text: words, top: '25' });
  assert.equal(r.table.rows.length, 25);
  assert.equal(r.items[2].value, '40');
  assert.match(r.table.caption, /Top 25 of 40/);
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => app.spec.compute({ ...form, text: '  ' }), /Paste some text/);
  assert.throws(() => app.spec.compute({ ...form, minLen: 'two' }), /valid number for Shortest word/);
  assert.throws(() => app.spec.compute({ ...form, minLen: '0' }), /at least 1/);
  assert.throws(() => app.spec.compute({ ...form, text: 'a an the', skipCommon: true }), /No words left/);
  assert.throws(() => app.spec.compute({ ...form, top: '7' }), /how many words/);
});
