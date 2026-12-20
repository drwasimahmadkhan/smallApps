const test = require('node:test');
const assert = require('node:assert/strict');
const { plan, spec } = require('./logic.js');
const form = { essential: '120,000', saved: '200,000', job: 'normal', months: '12' };

test('plan: 6 months of 100 with 150 saved needs 450 more, 50 a month over 9 months', () => {
  const r = plan(100, 150, 6, 9);
  assert.equal(r.target, 600); assert.equal(r.gap, 450); assert.equal(r.covered, 1.5); assert.equal(r.perMonth, 50);
});
test('defaults by hand: 6 x 120,000 = 720,000; 200,000 covers 1.7 months; 520,000 / 12 = 43,333.33', () => {
  const r = spec.compute(form);
  assert.equal(r.items[0].value, '720,000.00 (6 months)');
  assert.equal(r.items[1].value, '1.7 months');
  assert.equal(r.items[2].value, '520,000.00');
  assert.equal(r.items[3].value, '43,333.33');
});
test('freelance income uses 9 months', () => { assert.equal(spec.compute({ ...form, job: 'variable' }).items[0].value, '1,080,000.00 (9 months)'); });
test('target reached and blank savings', () => {
  assert.equal(spec.compute({ essential: '100', saved: '1000', job: 'stable', months: '6' }).items[2].value, 'Target reached');
  assert.equal(spec.compute({ ...form, saved: '' }).items[1].value, '0.0 months');
});
test('rejects bad input', () => {
  assert.throws(() => spec.compute({ ...form, essential: '0' }), /greater than 0/);
  assert.throws(() => spec.compute({ ...form, saved: '-100' }), /at least 0/);
  assert.throws(() => spec.compute({ ...form, months: '0' }), /at least 1/);
  assert.throws(() => spec.compute({ ...form, job: 'x' }), /income type/);
});
test('re-audit: progress shown as a % and as two bars on one scale; hex input refused', () => {
  const r = spec.compute(form);
  assert.equal(r.items[4].value, '27.8% of the target'); // 200,000 / 720,000
  assert.deepEqual(r.bars.map(b => [b.label, b.display]), [['Saved now', '200,000'], ['Target', '720,000']]);
  assert.ok(r.bars[0].value < r.bars[1].value, 'saved bar is shorter than the target bar');
  const done = spec.compute({ essential: '100', saved: '1000', job: 'stable', months: '6' });
  assert.equal(done.items[3].value, '100.0% of the target');
  assert.throws(() => spec.compute({ ...form, saved: '0x10' }), /valid number for Emergency savings/);
});
