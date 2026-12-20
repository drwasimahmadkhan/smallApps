const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, evaluate } = require('./logic.js');
const criteria = [{ name: 'Rent', weight: '5', scores: '8, 6, 5' }, { name: 'Distance to work', weight: '3', scores: '5, 9, 6' }, { name: 'Size', weight: '2', scores: '7, 7, 9' }];

test('defaults by hand: A=(40+15+14)/10=6.9, B=(30+27+14)/10=7.1, C=(25+18+18)/10=6.1', () => {
  const r = spec.compute({ options: 'Flat A, Flat B, Flat C', scale: '10', criteria });
  assert.equal(r.items[0].value, 'Flat B');
  assert.equal(r.items[1].value, '7.10 / 10 (71.0%)');
  assert.equal(r.items[2].value, '0.20 points over Flat A');
  assert.deepEqual(r.table.rows.map(x => x[1]), ['Flat B', 'Flat A', 'Flat C']);
  assert.equal(r.table.rows[2][2], '6.10');
});

test('weights are relative: doubling every weight changes nothing', () => {
  const a = evaluate(['X', 'Y'], [{ weight: 1, scores: [4, 2] }, { weight: 3, scores: [1, 5] }]);
  const b = evaluate(['X', 'Y'], [{ weight: 2, scores: [4, 2] }, { weight: 6, scores: [1, 5] }]);
  // X = (4 + 3) / 4 = 1.75, Y = (2 + 15) / 4 = 4.25
  assert.ok(Math.abs(a.results[0].score - 1.75) < 1e-12);
  assert.ok(Math.abs(b.results[1].score - 4.25) < 1e-12);
});

test('ties share a rank and are reported as a tie', () => {
  const r = spec.compute({ options: 'Tea, Coffee', scale: '5', criteria: [{ name: 'Taste', weight: '1', scores: '4, 4' }] });
  assert.equal(r.items[0].label, 'Tied for best');
  assert.equal(r.items[0].value, 'Tea and Coffee');
  assert.equal(r.items[2].value, 'All options tie');
  assert.deepEqual(r.table.rows.map(x => x[0]), [1, 1]);
});

test('zero weight criteria are ignored but all-zero weights are refused', () => {
  const r = spec.compute({ options: 'A, B', scale: '10', criteria: [{ name: 'Price', weight: '1', scores: '2, 8' }, { name: 'Looks', weight: '0', scores: '10, 0' }] });
  assert.equal(r.items[0].value, 'B');
  assert.throws(() => spec.compute({ options: 'A, B', scale: '10', criteria: [{ name: 'Looks', weight: '0', scores: '1, 2' }] }), /weight above 0/);
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => spec.compute({ options: 'A, B, C', scale: '10', criteria: [{ name: 'Rent', weight: '5', scores: '8, 6' }] }), /enter 3 scores/);
  assert.throws(() => spec.compute({ options: 'A, B', scale: '10', criteria: [{ name: 'Rent', weight: '5', scores: '8, 11' }] }), /at most 10/);
  assert.throws(() => spec.compute({ options: 'A, B', scale: '5', criteria: [{ name: 'Rent', weight: '5', scores: '6, 1' }] }), /at most 5/);
  assert.throws(() => spec.compute({ options: 'A, B', scale: '10', criteria: [{ name: 'Rent', weight: 'lots', scores: '1, 2' }] }), /valid number for Row 1 weight/);
  assert.throws(() => spec.compute({ options: 'A, B', scale: '10', criteria: [{ name: 'Rent', weight: '0x5', scores: '1, 2' }] }), /valid number/);
  assert.throws(() => spec.compute({ options: 'A, a', scale: '10', criteria }), /different name/);
  assert.throws(() => spec.compute({ options: 'Only one', scale: '10', criteria }), /at least two options/);
  assert.throws(() => spec.compute({ options: 'A, B', scale: '10', criteria: [{ name: '', weight: '', scores: '' }] }), /at least one criterion/);
});
