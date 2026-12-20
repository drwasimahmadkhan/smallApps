const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const defaults = () => Object.fromEntries(app.spec.inputs.map(i => [i.id, i.value]));
const run = over => app.spec.compute(Object.assign(defaults(), over));

test('Hajj Tamattu for a man: 8 documents + 12 packing items + 16 rites = 36; Umrah comes first, then 8 Dhul Hijjah', () => {
  const r = run({});
  assert.equal(r.table.rows.length, 36);
  assert.equal(r.items[1].value, '0 of 36 done');
  assert.equal(r.items[2].value, '16 for Hajj Tamattu (Umrah first, then Hajj)');
  const rites = r.table.rows.filter(x => x[1] === 'Ritual');
  assert.match(rites[0][2], /^Umrah: make the intention and enter ihram/);
  assert.match(rites[2][3], /idtiba.*raml/);
  assert.equal(rites[6][2], 'Put on ihram for Hajj where you stay in Makkah, make the intention and go to Mina');
  assert.equal(rites[rites.length - 1][2], 'Tawaf al-Wada (farewell tawaf) just before you leave Makkah');
});

test('8 Dhul Hijjah on Friday 14 May 2027 dates every Hajj day: Arafah is Saturday 15 May, the 12th is Tuesday 18 May', () => {
  const r = run({});
  const rites = r.table.rows.filter(x => x[1] === 'Ritual');
  assert.equal(rites[6][4], '8 Dhul Hijjah (Friday, 14 May)');
  assert.equal(rites.find(x => /Day of Arafah/.test(x[2]))[4], '9 Dhul Hijjah (Saturday, 15 May)');
  assert.equal(rites.find(x => /Stone all three pillars again/.test(x[2]))[4], '12 Dhul Hijjah (Tuesday, 18 May)');
  assert.equal(r.items[3].value, 'Friday, 14 May 2027 to Tuesday, 18 May 2027');
  assert.equal(run({ day8: '' }).items[3].value, 'Enter the date of 8 Dhul Hijjah to see dates');
});

test('Umrah for a woman: 6 rites ending with a fingertip-length cut; Ifrad has no sacrifice; ticking moves "next"', () => {
  const r = run({ trip: 'umrah', who: 'woman', part: 'rituals' });
  assert.equal(r.table.rows.length, 6);
  assert.equal(r.table.rows[5][2], 'Cut a fingertip length from the end of the hair (taqsir)');
  assert.match(r.table.rows[1][3], /^Quietly for women/);
  assert.equal(r.items[3].value, 'Umrah has no fixed days');
  const ifrad = run({ trip: 'ifrad', part: 'rituals' }).table.rows.map(x => x[2]);
  assert.equal(ifrad.length, 11);
  assert.ok(!ifrad.some(x => /Sacrifice/.test(x)));
  assert.ok(run({ trip: 'qiran', part: 'rituals' }).table.rows.some(x => /Sacrifice/.test(x[2])));
  const d = run({ trip: 'umrah', who: 'woman', part: 'rituals', done: '1-2' });
  assert.match(d.items[0].value, /^3\. Tawaf: 7 rounds/);
  assert.equal(d.items[1].value, '2 of 6 done');
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => run({ trip: 'ziyarat' }), /Choose a valid trip/);
  assert.throws(() => run({ who: 'child' }), /Choose a valid traveller/);
  assert.throws(() => run({ day8: '2027-13-01' }), /Date of 8 Dhul Hijjah is not a real calendar date/);
  assert.throws(() => run({ done: 'all' }), /"all" is not an item number/);
  assert.throws(() => run({ done: '40' }), /only 36 items/);
});
