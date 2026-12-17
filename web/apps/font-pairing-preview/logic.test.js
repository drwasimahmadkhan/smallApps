const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const run = o => app.spec.compute(Object.assign({ pair: 'georgia-verdana', heading: 'palatino', body: 'segoe', title: 'Fresh mangoes', text: 'Packed the same day.', size: '16', ratio: '1.25' }, o));

test('major third scale from 16 px: h4 20, h3 25, h2 31.25, h1 39.06 (16 × 1.25⁴)', () => {
  const r = run({});
  assert.deepEqual(r.table.rows.map(x => x.slice(0, 3)), [['h1', '39.06', '2.441'], ['h2', '31.25', '1.953'], ['h3', '25', '1.563'], ['h4', '20', '1.25'], ['body', '16', '1']]);
  assert.equal(r.items[0].label, 'Heading 1 in Georgia (39.06px)');
  assert.equal(r.items[2].label, 'Body text in Verdana (16px)');
  assert.equal(r.items[0].value, 'Fresh mangoes');
});

test('perfect fifth from 18 px: 27, 40.5, 60.75, 91.13; CSS has the font stacks', () => {
  const r = run({ size: '18', ratio: '1.5', pair: 'custom', heading: 'trebuchet', body: 'georgia' });
  assert.deepEqual(r.table.rows.map(x => x[1]), ['91.13', '60.75', '40.5', '27', '18']);
  assert.match(r.text, /h1, h2, h3, h4 \{\n {2}font-family: 'Trebuchet MS', 'Lucida Grande', sans-serif;/);
  assert.match(r.text, /body \{\n {2}font-family: Georgia, 'Times New Roman', serif;\n {2}font-size: 1.125rem;/);
  assert.match(r.items[3].value, /^Good contrast/);
});

test('pairing tips flag clashes, display and monospace body text', () => {
  assert.match(app.tip('georgia', 'times'), /look alike/);
  assert.match(app.tip('arial', 'impact'), /display face/);
  assert.match(app.tip('georgia', 'courier'), /Monospace body/);
  assert.match(app.tip('segoe', 'segoe'), /One family/);
  assert.match(app.tip('georgia', 'nastaliq'), /line height \(about 2\)/);
  assert.match(run({ pair: 'custom', heading: 'georgia', body: 'nastaliq' }).text, /line-height: 2;/);
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => run({ title: '  ' }), /Type a heading/);
  assert.throws(() => run({ text: '' }), /Type a paragraph/);
  assert.throws(() => run({ size: '9' }), /at least 10/);
  assert.throws(() => run({ size: 'big' }), /valid number/);
  assert.throws(() => run({ pair: 'custom', heading: 'comic' }), /Choose a valid heading font/);
  assert.throws(() => run({ ratio: '3' }), /Choose a valid heading scale/);
});
