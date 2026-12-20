const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const defaults = () => Object.fromEntries(app.spec.inputs.map(i => [i.id, i.value]));

test('defaults by hand: yes = Khan 4 + Sana 2 + Chaudhry 5 + Ayesha 1+1 + Javed 2 = 15; maybe 3; expected 15 × 0.9 + 3 × 0.5 = 15', () => {
  const r = app.spec.compute(defaults());
  const val = l => r.items.find(i => i.label === l).value;
  assert.equal(val('Expected turnout'), 'about 15 people');
  assert.equal(val('Coming'), '15 people (5 replies)');
  assert.equal(val('Maybe'), '3 people (1 reply)');
  assert.equal(val('Not coming'), '1 reply (1 invited seat)');
  assert.equal(val('No reply yet'), '1 (2 seats): Dr. Rizvi');
  assert.equal(val('Reply rate'), '6 of 7 invites (86%)');
  assert.equal(val('Most who could come'), '20 (every yes, maybe and unanswered seat)'); // 15 + 3 + 2
  assert.equal(val('Venue'), 'fits everyone who could come (0 spare)');
  assert.equal(val('Check'), 'Ayesha: 2 coming but 1 invited; Uncle Javed: replied but is not on the invite list (check the spelling)');
  assert.deepEqual(r.table.rows.map(x => x[2]), ['Coming', 'Coming', 'Coming', 'Coming', 'Coming', 'Maybe', 'No reply yet', 'Not coming']);
});

test('reply formats: colon, dash, comma; Urdu words; +N; the later answer wins; names with commas', () => {
  assert.deepEqual(app.parseReply('Sana, Imran: shayad', 0), { name: 'Sana, Imran', ans: 'maybe', count: null, plus: false });
  assert.deepEqual(app.parseReply('Bilal - nahi', 0), { name: 'Bilal', ans: 'no', count: null, plus: false });
  assert.deepEqual(app.parseReply('Rizvi, ji 3 log', 0), { name: 'Rizvi', ans: 'yes', count: 3, plus: false });
  const r = app.spec.compute({ invited: 'Ali (3)\nZara', replies: 'Ali: maybe\nali: yes\nZara: yes +2', capacity: '4', maybePct: '50', noShowPct: '0' });
  const val = l => r.items.find(i => i.label === l).value;
  assert.equal(val('Coming'), '6 people (2 replies)'); // Ali's later "yes" counts his party of 3; Zara + 2
  assert.equal(val('Changed answers'), '1 (the later line counts)');
  assert.equal(val('Venue'), 'OVER by 2 on the expected count');
});

test('estimates use your rates: 40 yes and 10 maybe at 25% maybe and 20% no-show = 32 + 2.5 -> about 35', () => {
  const invited = Array.from({ length: 10 }, (_, i) => `Family ${i + 1} (5)`).join('\n');
  const replies = Array.from({ length: 8 }, (_, i) => `Family ${i + 1}: yes`).concat(['Family 9: maybe', 'Family 10: maybe']).join('\n');
  const r = app.spec.compute({ invited, replies, capacity: '', maybePct: '25', noShowPct: '20' });
  assert.equal(r.items[0].value, 'about 35 people'); // 40 × 0.8 = 32, 10 × 0.25 = 2.5, 34.5 rounds to 35
  assert.equal(r.items.find(i => i.label === 'No reply yet').value, 'everyone has replied');
  assert.ok(!r.items.some(i => i.label === 'Venue'));
});

test('bad input is refused with a friendly message', () => {
  const v = o => Object.assign(defaults(), o);
  assert.throws(() => app.spec.compute(v({ replies: 'Bilal: will see' })), /"will see" is not yes, no or maybe/);
  assert.throws(() => app.spec.compute(v({ replies: 'Bilal yes' })), /write it as "Name: yes 3"/);
  assert.throws(() => app.spec.compute(v({ replies: 'Bilal: yes 0' })), /Write "no" instead/);
  assert.throws(() => app.spec.compute(v({ invited: 'Ali\nali' })), /on the invite list twice/);
  assert.throws(() => app.spec.compute(v({ invited: 'Ali (0)' })), /at least 1/);
  assert.throws(() => app.spec.compute(v({ maybePct: '150' })), /at most 100/);
  assert.throws(() => app.spec.compute(v({ noShowPct: 'ten' })), /valid number/);
  assert.throws(() => app.spec.compute(v({ capacity: '12.5' })), /whole number/);
});
