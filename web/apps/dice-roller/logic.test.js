const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../../shared/lib.js');
const { spec, parse, distribution, rollOnce } = require('./logic.js');
const run = v => spec.compute(Object.assign({ dice: '2d6', times: '1', target: '', seed: '5' }, v));
const chance = (dice, t) => { const d = distribution(parse(dice)); let p = 0; d.p.forEach((x, i) => { if (d.min + i >= t) p += x; }); return p; };

test('2d6: 2 to 12, average 7, a 7 comes up 6 times in 36, 10 or more also 6 in 36', () => {
  const r = run({ target: '10' });
  assert.equal(r.items[2].value, '2 / 12');
  assert.equal(r.items[3].value, '7');
  assert.equal(r.items[4].value, '16.67%');
  assert.equal(r.bars.length, 11);
  assert.equal(r.bars[5].label, '7');
  assert.equal(r.bars[5].display, '16.67%');
  const t = Number(r.items[0].value);
  assert.ok(t >= 2 && t <= 12);
});

test('d20+5 averages 15.5; 3d6 makes 18 only 1 time in 216; 1d6-1d6 is symmetric around 0', () => {
  assert.equal(run({ dice: 'd20 + 5' }).items[3].value, '15.5');
  assert.ok(Math.abs(chance('d20+5', 20) - 6 / 20) < 1e-12);
  assert.ok(Math.abs(chance('3d6', 18) - 1 / 216) < 1e-12);
  const d = distribution(parse('1d6-1d6'));
  assert.equal(d.min, -5);
  assert.ok(Math.abs(d.p[5] - 6 / 36) < 1e-12); // a difference of 0
});

test('4d6kh3 (keep highest 3): average 15869/1296 = 12.24, an 18 needs three or four sixes = 21/1296', () => {
  const r = run({ dice: '4d6kh3', target: '18' });
  assert.equal(r.items[2].value, '3 / 18');
  assert.equal(r.items[3].value, '12.24');
  assert.equal(r.items[4].value, '1.62%');
  // the dropped die is shown in brackets and the total counts only the kept three
  const one = rollOnce(parse('4d6kh3'), L.rng(9));
  const m = /\[(.*)\]/.exec(one.detail)[1].split(', ');
  assert.equal(m.filter(x => x.startsWith('(')).length, 1);
  assert.equal(one.total, m.filter(x => !x.startsWith('(')).map(Number).reduce((a, b) => a + b, 0));
});

test('seeded rolls repeat; many rolls each stay in range; d% is 1 to 100', () => {
  const a = run({ times: '50', dice: 'd%' }), b = run({ times: '50', dice: 'd%' });
  assert.equal(a.items[0].value, b.items[0].value);
  const totals = a.items[0].value.split(', ').map(Number);
  assert.equal(totals.length, 50);
  assert.ok(totals.every(x => x >= 1 && x <= 100));
  assert.equal(a.table.rows.length, 50);
});

test('refuses unreadable or impossible dice with a friendly message', () => {
  assert.throws(() => run({ dice: '' }), /Enter the dice/);
  assert.throws(() => run({ dice: '2x6' }), /Could not read/);
  assert.throws(() => run({ dice: '2d1' }), /2 to 1000 sides/);
  assert.throws(() => run({ dice: '101d6' }), /between 1 and 100 dice/);
  assert.throws(() => run({ dice: '3d6kh4' }), /keep between 1 and 3/);
  assert.throws(() => run({ dice: '2d6++1' }), /Could not read/);
  assert.throws(() => run({ times: '0' }), /at least 1/);
  assert.throws(() => run({ target: 'ten' }), /valid number/);
});
