const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const defaults = () => Object.fromEntries(app.spec.inputs.map(i => [i.id, i.value]));
const run = over => app.spec.compute(Object.assign(defaults(), over));

test('every one of the 28 phrases has a phrase and a guide in all 6 languages', () => {
  assert.equal(app.PHRASES.length, 28);
  for (const p of app.PHRASES) for (const k of Object.keys(app.LANGS)) {
    assert.ok(Array.isArray(p[2][k]) && p[2][k][0].trim() && p[2][k][1].trim(), `${p[1]} in ${k}`);
  }
  assert.deepEqual(['basics', 'travel', 'food', 'shopping', 'emergency'].map(c => app.PHRASES.filter(p => p[0] === c).length), [8, 6, 5, 4, 5]);
});

test('defaults: all 28 Arabic phrases; known phrases checked against a dictionary', () => {
  const r = run({});
  assert.equal(r.items[0].value, '28 in Arabic');
  assert.deepEqual(r.table.rows[1], ['Thank you', 'شكرا', 'shuk-ran']);
  assert.match(r.items[1].value, /^Saudi Arabia 911/);
  assert.equal(r.table.columns.length, 3);
  assert.match(r.text, /^Arabic phrase card\n\nHello\n  السلام عليكم\n  \(as-salaamu alaykum\)/);
  assert.equal(r.filename, 'phrases-ar.txt');
});

test('search and compare: "halal" in Turkish next to Malay; Mandarin food topic has 5 phrases', () => {
  const r = run({ lang: 'tr', compare: 'ms', search: 'Halal' });
  assert.deepEqual(r.table.columns, ['English', 'Turkish', 'Say it', 'Malay', 'Say it (Malay)']);
  assert.deepEqual(r.table.rows, [['Is this halal?', 'Bu helal mi?', 'boo heh-lal mee?', 'Adakah ini halal?', 'ah-dah-kah ee-nee hah-lal?']]);
  assert.equal(r.items[0].value, '1 in Turkish and Malay');
  const z = run({ lang: 'zh', cat: 'food' });
  assert.equal(z.table.rows.length, 5);
  assert.equal(z.table.rows.find(x => x[0] === 'The bill, please')[1], '请结账');
  assert.equal(run({ lang: 'th', cat: 'emergency' }).items[1].value, '191 police, 1669 ambulance, 1155 tourist police');
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => run({ search: 'spaceship' }), /No phrase matches "spaceship"/);
  assert.throws(() => run({ cat: 'food', search: 'police' }), /No phrase in Food matches "police"/);
  assert.throws(() => run({ lang: 'xx' }), /Choose a valid language/);
  assert.throws(() => run({ lang: 'fr', compare: 'fr' }), /different language/);
  assert.throws(() => run({ cat: 'hotel' }), /Choose a valid topic/);
  assert.throws(() => run({ search: 'x'.repeat(41) }), /under 40 characters/);
});
