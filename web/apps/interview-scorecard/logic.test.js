const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const criteria = [{ name: 'Technical skills', weight: '40' }, { name: 'Communication', weight: '25' }, { name: 'Problem solving', weight: '20' }, { name: 'Team fit', weight: '15' }];
const base = { criteria, scale: '5', candidates: 'Ayesha: 4, 5, 3, 4\nBilal: 5, 2, 4, 3\nSana: 3, 4, 5, 5', minimum: '3' };
const run = o => app.spec.compute(Object.assign({}, base, o));

test('by hand: Ayesha 0.4x4 + 0.25x5 + 0.2x3 + 0.15x4 = 4.05; Sana 3.95; Bilal 3.75', () => {
  const r = run({});
  assert.deepEqual(r.table.rows.map(x => [x[0], x[1], x[2], x[3]]), [[1, 'Ayesha', '4.05 / 5', '81.0%'], [2, 'Sana', '3.95 / 5', '79.0%'], [3, 'Bilal', '3.75 / 5', '75.0%']]);
  assert.equal(r.items[0].value, 'Ayesha (4.05 / 5, 81.0%)');
  assert.equal(r.items[1].value, '0.10 points ahead of Sana (close: compare notes before deciding)');
});
test('strongest and weakest list every criterion that ties; minimum flags', () => {
  const r = run({});
  assert.deepEqual(r.table.rows[1].slice(4), ['Problem solving, Team fit', 'Technical skills', '—']);
  assert.deepEqual(r.table.rows[2].slice(4), ['Technical skills', 'Communication', 'Communication']);
  // Bilal is below 3 in Communication; with a minimum of 4 everyone has a 3 or less somewhere
  assert.equal(run({ minimum: '4' }).items[2].value, 'Nobody');
  assert.equal(run({ minimum: '' }).items[2].value, 'No minimum set');
});
test('weights need not add up to 100; ties share a rank; a 0-10 scale', () => {
  const r = run({ criteria: [{ name: 'Skill', weight: '2' }, { name: 'Attitude', weight: '1' }], scale: '10', minimum: '', candidates: 'Ali: 9, 6\nHina: 8, 8\nOmar: 7.5, 9' });
  // Ali (18 + 6) / 3 = 8; Hina (16 + 8) / 3 = 8; Omar (15 + 9) / 3 = 8: a three-way tie
  assert.deepEqual(r.table.rows.map(x => [x[0], x[2]]), [[1, '8.00 / 10'], [1, '8.00 / 10'], [1, '8.00 / 10']]);
  assert.equal(r.items[0].label, 'Tied first');
  assert.equal(r.items[3].value, 'Skill 66.7%, Attitude 33.3%');
  const s = app.score([{ name: 'A', weight: 1 }], [{ name: 'X', scores: [4] }, { name: 'Y', scores: [4] }, { name: 'Z', scores: [2] }], 5, null);
  assert.deepEqual(s.res.map(x => x.rank), [1, 1, 3]);
});
test('bars show each candidate as a share of the top mark', () => {
  const r = run({});
  assert.deepEqual(r.bars[0], { label: 'Ayesha', value: 81, max: 100, display: '81.0%' });
});
test('refuses wrong score counts, out-of-range marks and duplicates with a friendly message', () => {
  assert.throws(() => run({ candidates: 'Ayesha: 4, 5, 3' }), /3 scores given but there are 4 criteria/);
  assert.throws(() => run({ candidates: 'Ayesha: 4, 5, 3, 6' }), /at most 5/);
  assert.throws(() => run({ candidates: 'Ayesha: 4, 5, 3, 3.3' }), /whole or half marks/);
  assert.throws(() => run({ candidates: 'Ayesha: 4, 5, 3, good' }), /valid number for Ayesha's Team fit score/);
  assert.throws(() => run({ candidates: 'Ayesha 4 5 3 4' }), /a colon/);
  assert.throws(() => run({ candidates: 'Ali: 1, 1, 1, 1\nali: 2, 2, 2, 2' }), /listed twice/);
  assert.throws(() => run({ candidates: '' }), /at least one candidate/);
  assert.throws(() => run({ criteria: [{ name: 'A', weight: '0' }] }), /greater than 0/);
  assert.throws(() => run({ criteria: [{ name: 'A', weight: '1' }, { name: 'a', weight: '1' }] }), /listed twice/);
  assert.throws(() => run({ criteria: [] }), /at least one criterion/);
  assert.throws(() => run({ minimum: '6' }), /at most 5/);
  assert.throws(() => run({ scale: '7' }), /valid score scale/);
});
