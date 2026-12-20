const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, ratioText, nearest } = require('./logic.js');
const run = v => spec.compute(Object.assign({ w: '1920', h: '1080', nw: '', nh: '', round: 'px' }, v));
const item = (r, label) => (r.items.find(i => i.label === label) || {}).value;

test('1920 × 1080 is 16:9; a new width of 1280 gives 720', () => {
  const r = run({ nw: '1280' });
  assert.equal(r.items[0].value, '1,280 × 720');
  assert.equal(item(r, 'Scale'), '66.67%');
  assert.equal(item(r, 'Aspect ratio'), '16:9');
  assert.equal(item(r, 'Nearest common ratio'), '16:9 (exact)');
  assert.deepEqual(r.table.rows[0], ['640', '360', 'yes']);
});

test('1366 × 768 simplifies to 683:384, about 0.05% wider than 16:9; a 4:3 photo to height 600 is 800 wide', () => {
  assert.equal(ratioText(1366, 768), '683:384');
  const n = nearest(1366 / 768);
  assert.equal(n.name, '16:9');
  assert.ok(Math.abs(n.off - 0.0488) < 0.001); // 1.778646 / 1.777778 - 1
  const r = run({ w: '4000', h: '3000', nh: '600' });
  assert.equal(r.items[0].value, '800 × 600');
  assert.equal(item(r, 'Aspect ratio'), '4:3');
});

test('fit 4000 × 3000 into 1920 × 1080: 1440 × 1080 with 480 px of side bars; fill: 1920 × 1440 cutting 360 from the height', () => {
  const r = run({ w: '4000', h: '3000', nw: '1920', nh: '1080' });
  assert.equal(r.items[0].value, '1,440 × 1,080');
  assert.equal(r.items[1].value, '480 of empty width (side bars)');
  assert.equal(r.items[2].value, '1,920 × 1,440, 360 cut from the height');
  assert.equal(r.items[3].value, '36.00%');
});

test('even rounding for video and decimals for prints', () => {
  // 1000 × 750 to width 854: 640.5 -> even 640, whole 641 (round half up)
  assert.equal(run({ w: '1000', h: '750', nw: '854', round: 'even' }).items[1].value, '640 (exactly 640.5)');
  assert.equal(run({ w: '1000', h: '750', nw: '854' }).items[1].value, '641 (exactly 640.5)');
  // a 6 × 4 inch print to 10 inches wide = 6.67 high; a decimal size has a decimal ratio
  const p = run({ w: '6', h: '4', nw: '10', round: 'dec' });
  assert.equal(p.items[1].value, '6.67 (exactly 6.6667)');
  // 8.5 × 11 inches = 85:110 = 17:22 (US Letter); A4 210 × 297 mm = 70:99
  assert.equal(item(run({ w: '8.5', h: '11' }), 'Aspect ratio'), '17:22');
  assert.equal(ratioText(210, 297), '70:99');
  assert.equal(ratioText(Math.PI, 1), '3.1416:1'); // too many decimals to scale
});

test('refuses zero, negative and unreadable sizes with a friendly message', () => {
  assert.throws(() => run({ w: '0' }), /greater than 0/);
  assert.throws(() => run({ h: '-5' }), /greater than 0/);
  assert.throws(() => run({ nw: 'abc' }), /valid number for New width/);
  assert.throws(() => run({ w: '2000000' }), /at most 1000000/);
  assert.throws(() => run({ round: 'x' }), /Choose a valid rounding/);
});

test('a very thin picture never rounds a side down to 0', () => {
  // 1000 × 1 to width 100: height 0.1 shows as 1 px (2 for video), not 0
  assert.equal(run({ w: '1000', h: '1', nw: '100' }).items[0].value, '100 × 1');
  assert.equal(run({ w: '1000', h: '1', nw: '100', round: 'even' }).items[0].value, '100 × 2');
  assert.equal(run({ w: '1000', h: '1', nw: '100' }).items[1].value, '1 (exactly 0.1)');
  assert.deepEqual(run({ w: '1000', h: '1' }).table.rows[0], ['640', '1', 'rounded from 0.64']);
});
