const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const blank = { name: 'TutorDoor', problem: '', alternatives: '', segments: '', adopters: '', uvp: '', concept: '', solution: '', channels: '', revenue: '', costs: '', metrics: '', advantage: '',
  fixed: '', price: '', variable: '', layout: 'list', width: '130' };
const run = o => app.spec.compute(Object.assign({}, blank, o));

test('break-even by hand: 1,50,000 ÷ (3,000 − 500) = 60 customers; 1,00,000 ÷ 750 = 133.3, so 134', () => {
  assert.deepEqual(app.breakEven(150000, 3000, 500), { margin: 2500, customers: 60 });
  assert.equal(app.breakEven(100000, 1200, 450).customers, 134);
  assert.equal(app.breakEven(0, 100, 0).customers, 0);
  const r = run({ problem: 'Hard to find tutors', fixed: '1,50,000', price: '3000', variable: '500' });
  assert.equal(r.items[1].value, '60 (Rs 1,50,000 ÷ Rs 2,500.00 kept per customer)');
  assert.equal(r.items[2].value, 'Rs 1,80,000 a month');
});
test('without money figures there is no break-even line', () => {
  const r = run({ problem: 'Hard to find tutors' });
  assert.equal(r.items.length, 2);
  assert.equal(r.items[0].value, '1 of 9 (empty: Customer Segments, Unique Value Proposition, Solution, Channels, Revenue Streams, Cost Structure, Key Metrics, Unfair Advantage)');
});
test('tips when the canvas rules are broken', () => {
  const r = run({ problem: 'a\nb\nc\nd', uvp: 'one\ntwo', segments: 'Parents', solution: 'w\nx\ny\nz\nv' });
  assert.equal(r.items[1].value, 'List only the top 1 to 3 problems. Keep the unique value proposition to one short sentence. Name your early adopters: the customers who need this most, first. ' +
    'Write how people solve the problem today (existing alternatives). Keep one simple solution per problem; more features can wait.');
});
test('list layout numbers blocks in fill order with sub-blocks under them; the grid lines are all one width', () => {
  const r = run({ problem: 'Tutors hard to judge', alternatives: 'Relatives', uvp: 'Vetted tutors', concept: 'Careem for tuition' });
  assert.match(r.text, /^LEAN CANVAS: TutorDoor\n\n1\. PROBLEM\n- Tutors hard to judge\nExisting alternatives:\n- Relatives\n\n2\. CUSTOMER SEGMENTS\n\(empty\)\n\n3\. UNIQUE VALUE PROPOSITION\n- Vetted tutors\nHigh-level concept:\n- Careem for tuition/);
  const g = run({ problem: 'Tutors hard to judge', layout: 'grid', width: '150' }).text.split('\n').slice(2);
  assert.deepEqual([...new Set(g.map(l => l.length))], [146]); // floor(144 / 5) = 28; 5 x 28 + 6
});
test('refuses bad money figures and empty canvases with a friendly message', () => {
  assert.throws(() => run({ problem: 'x', fixed: '50000', price: '500', variable: '500' }), /more than the cost per customer/);
  assert.throws(() => run({ problem: 'x', fixed: '50000' }), /both the monthly fixed costs and the price/);
  assert.throws(() => run({ problem: 'x', fixed: 'lots', price: '100' }), /valid number for Monthly fixed costs/);
  assert.throws(() => run({ problem: 'x', fixed: '-1', price: '100' }), /at least 0/);
  assert.throws(() => run({ problem: 'x', fixed: '100', price: '0' }), /greater than 0/);
  assert.throws(() => run({}), /Fill at least one block/);
  assert.throws(() => run({ name: '' }), /Name the startup/);
  assert.throws(() => run({ problem: Array.from({ length: 9 }, (_, i) => 'p' + i).join('\n') }), /8 points or fewer/);
});
