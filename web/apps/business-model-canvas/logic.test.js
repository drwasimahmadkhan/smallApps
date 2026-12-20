const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const empty = { name: 'Chai stall', segments: '', value: '', channels: '', relationships: '', revenue: '', resources: '', activities: '', partners: '', costs: '', layout: 'grid', width: '130' };
const run = o => app.spec.compute(Object.assign({}, empty, o));

test('word wrap: greedy by words, long words split', () => {
  assert.deepEqual(app.wrap('the quick brown fox', 9), ['the quick', 'brown fox']);
  assert.deepEqual(app.wrap('abcdefghij', 4), ['abcd', 'efgh', 'ij']);
  assert.deepEqual(app.wrap('', 5), ['']);
});
test('grid: width 130 gives five 24-character columns, every line 5 x 24 + 6 = 126 characters', () => {
  const r = run({ value: 'Fresh doodh patti in two minutes', costs: 'Milk\nTea leaves\nSugar', revenue: 'Cup of chai Rs 80' });
  const lines = r.text.split('\n').slice(2);
  assert.deepEqual([...new Set(lines.map(l => l.length))], [126]);
  assert.match(lines[1], /^\| KEY PARTNERS {11}\| KEY ACTIVITIES {9}\| VALUE PROPOSITIONS {5}\|/);
  // 22 characters inside a column, 20 after "- ": "Fresh doodh patti in" is exactly 20
  assert.ok(r.text.includes('| - Fresh doodh patti in |'));
  assert.ok(r.text.includes('|   two minutes          |'));
  assert.ok(r.text.includes('| COST STRUCTURE'));
  // width 100: floor(94 / 5) = 18 per column, 96 characters per line; long headings wrap
  const narrow = run({ value: 'x', width: '100' }).text.split('\n').slice(2);
  assert.deepEqual([...new Set(narrow.map(l => l.length))], [96]);
});
test('progress: blocks filled, points, empty blocks and the next block in fill order', () => {
  const r = run({ value: 'Fresh chai', revenue: 'Rs 80 a cup\nBiscuits' });
  assert.equal(r.items[0].value, '2 of 9');
  assert.equal(r.items[1].value, '3');
  assert.equal(r.items[2].value, 'Customer Segments, Channels, Customer Relationships, Key Resources, Key Activities, Key Partners, Cost Structure');
  assert.match(r.items[3].value, /^Customer Segments: Who are you creating value for/);
  assert.deepEqual(r.table.rows[0], [1, 'Customer Segments', '(empty)']);
  assert.deepEqual(r.table.rows[4], [5, 'Revenue Streams', 'Rs 80 a cup']);
});
test('list layout, bullets stripped, complete canvas', () => {
  const all = {}; for (const [k] of app.BLOCKS) all[k] = '- point for ' + k;
  const r = run(Object.assign(all, { layout: 'list' }));
  assert.equal(r.items[2].value, 'none: the canvas is complete');
  assert.match(r.text, /^BUSINESS MODEL CANVAS: Chai stall\n\nCUSTOMER SEGMENTS\n- point for segments\n\nVALUE PROPOSITIONS\n/);
});
test('refuses empty canvases, overlong blocks and bad widths with a friendly message', () => {
  assert.throws(() => run({}), /Fill at least one block/);
  assert.throws(() => run({ name: '', value: 'x' }), /Name the business/);
  assert.throws(() => run({ value: Array.from({ length: 11 }, (_, i) => 'p' + i).join('\n') }), /10 points or fewer/);
  assert.throws(() => run({ value: 'x'.repeat(151) }), /under 150 characters/);
  assert.throws(() => run({ value: 'x', width: '80' }), /at least 100/);
  assert.throws(() => run({ value: 'x', width: 'wide' }), /valid number for Grid width/);
  assert.throws(() => run({ value: 'x', layout: 'toString' }), /valid layout/);
});
