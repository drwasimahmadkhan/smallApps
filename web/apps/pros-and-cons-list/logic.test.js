const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, weigh } = require('./logic.js');
const items = [
  { side: 'pro', text: 'Higher salary', weight: '8' }, { side: 'pro', text: 'Better career growth', weight: '5' }, { side: 'pro', text: 'Bigger city', weight: '3' },
  { side: 'con', text: 'Away from family', weight: '7' }, { side: 'con', text: 'Higher rent', weight: '4' }];

test('defaults by hand: pros 8+5+3=16, cons 7+4=11, net +5, pro share 16/27=59.3%', () => {
  const r = spec.compute({ decision: 'Job', items, margin: '10' });
  assert.equal(r.items[0].value, 'Leans yes (pros outweigh cons)');
  assert.equal(r.items[1].value, '16 from 3 point(s)');
  assert.equal(r.items[2].value, '11 from 2 point(s)');
  assert.equal(r.items[3].value, '+5');
  assert.equal(r.items[4].value, '59.3%');
  assert.equal(r.items[5].value, 'Higher salary (8)');
  assert.equal(r.items[6].value, 'Away from family (7)');
  assert.deepEqual(r.table.rows[1], ['Con', 'Away from family', 7]);
});

test('close call: 6 vs 5 is a gap of 1/11 = 9.1% of the weight, inside a 10% margin', () => {
  const w = weigh([{ side: 'pro', weight: 6 }, { side: 'con', weight: 5 }], 10);
  assert.equal(w.verdict, 'Close call');
  assert.ok(Math.abs(w.lead - 100 / 11) < 1e-9);
  assert.equal(weigh([{ side: 'pro', weight: 6 }, { side: 'con', weight: 5 }], 5).verdict, 'Leans yes (pros outweigh cons)');
});

test('cons winning and one-sided lists', () => {
  const r = spec.compute({ decision: '', items: [{ side: 'pro', text: 'Cheap', weight: '2' }, { side: 'con', text: 'Unsafe', weight: '9' }], margin: '10' });
  assert.equal(r.items[0].value, 'Leans no (cons outweigh pros)');
  assert.equal(r.items[3].value, '-7');
  assert.equal(weigh([{ side: 'pro', weight: 3 }], 10).verdict, 'Only pros listed: leans yes');
  assert.equal(spec.compute({ decision: 'x', items: [{ side: 'con', text: 'Risky', weight: '4' }], margin: '' }).items[5].value, 'None listed');
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => spec.compute({ decision: 'x', items: [{ side: 'pro', text: 'A', weight: '11' }], margin: '10' }), /at most 10/);
  assert.throws(() => spec.compute({ decision: 'x', items: [{ side: 'pro', text: 'A', weight: '2.5' }], margin: '10' }), /whole number from 1 to 10/);
  assert.throws(() => spec.compute({ decision: 'x', items: [{ side: 'pro', text: 'A', weight: '' }], margin: '10' }), /Enter a weight/);
  assert.throws(() => spec.compute({ decision: 'x', items: [{ side: 'maybe', text: 'A', weight: '3' }], margin: '10' }), /Pro or Con/);
  assert.throws(() => spec.compute({ decision: 'x', items: [], margin: '10' }), /at least one pro or con/);
  assert.throws(() => spec.compute({ decision: 'x', items, margin: 'ten' }), /valid number/);
  assert.throws(() => spec.compute({ decision: 'x', items, margin: '80' }), /at most 50/);
});
