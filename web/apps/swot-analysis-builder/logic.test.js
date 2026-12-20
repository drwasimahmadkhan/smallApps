const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const base = { subject: 'Corner café', s: 'Loyal customers | 5\nCentral location', w: 'No online orders | 4', o: 'Delivery apps growing | 5', t: 'Rising milk prices | 3\nNew café opening nearby | 4' };
const run = o => app.spec.compute(Object.assign({}, base, o));

test('lines are read with importance, default 3, bullets stripped, sorted most important first', () => {
  assert.deepEqual(app.parseBox('- Low rent\n2) Good chef | 5\n\n• Parking | 1', 'Strengths'),
    [{ point: 'Good chef', weight: 5, order: 1 }, { point: 'Low rent', weight: 3, order: 0 }, { point: 'Parking', weight: 1, order: 2 }]);
});
test('by hand: inside 5 + 3 − 4 = +4, outside 5 − (3 + 4) = −2, so defend with strengths (ST)', () => {
  const r = run({});
  assert.equal(r.items[0].value, 'Strong inside but risky outlook: defend with your strengths (ST strategies)');
  assert.equal(r.items[1].value, '+4 (8 − 4)');
  assert.equal(r.items[2].value, '-2 (5 − 7)');
  assert.equal(r.items[3].value, '2 strengths, 1 weakness, 1 opportunity, 2 threats');
  // threats sorted: the café (4) comes before milk prices (3)
  assert.deepEqual(r.table.rows[4], ['Threats', 'New café opening nearby', 4]);
  assert.equal(r.items[6].value, 'Use "Loyal customers" to protect against "New café opening nearby".');
});
test('all four strategy pairings when every box has a point', () => {
  const r = run({});
  assert.deepEqual(r.items.slice(4).map(i => i.label.split(' ')[0]), ['SO', 'WO', 'ST', 'WT']);
  assert.equal(r.items[4].value, 'Use "Loyal customers" to make the most of "Delivery apps growing".');
  assert.match(r.text, /^SWOT ANALYSIS: Corner café\n\nSTRENGTHS \(2\)\n  - Loyal customers \[5\/5\]\n  - Central location \[3\/5\]/);
});
test('empty boxes: no pairing for them, shown as "none yet", other positions', () => {
  const r = run({ s: '', o: '' });
  assert.equal(r.items[0].value, 'Weak inside and risky outlook: cut risks and costs (WT strategies)');
  assert.deepEqual(r.items.slice(4).map(i => i.label.split(' ')[0]), ['WT']);
  assert.match(r.text, /STRENGTHS \(0\)\n  \(none yet\)/);
  assert.equal(run({ w: '', t: '' }).items[0].value, 'Strong inside, good outlook: grow (SO strategies)');
  assert.equal(run({ s: 'A | 1', w: 'B | 5', t: '' }).items[0].value, 'Good outlook but weak inside: fix weaknesses first (WO strategies)');
});
test('refuses bad importance marks, empty analyses and overlong lists with a friendly message', () => {
  assert.throws(() => run({ s: 'Good chef | 6' }), /at most 5/);
  assert.throws(() => run({ s: 'Good chef | high' }), /importance from 1 to 5/);
  assert.throws(() => run({ s: 'Good chef | 2.5' }), /importance from 1 to 5/);
  assert.throws(() => run({ s: ' | 4' }), /write the point/);
  assert.throws(() => run({ s: '', w: '', o: '', t: '' }), /at least one point/);
  assert.throws(() => run({ subject: '' }), /Name the business/);
  assert.throws(() => run({ o: Array.from({ length: 16 }, (_, i) => 'p' + i).join('\n') }), /15 most important/);
});
