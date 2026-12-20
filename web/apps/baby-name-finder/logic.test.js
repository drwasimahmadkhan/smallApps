const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, NAMES, find } = require('./logic.js');
const run = o => spec.compute(Object.assign({ q: '', gender: 'all', origin: 'all', letter: '' }, o));
const names = r => r.table.rows.map(x => x[0]);

test('search by meaning: "light" and "lion" (checked against the list by hand)', () => {
  const r = run({ q: 'light' });
  assert.deepEqual(names(r), ['Ayla', 'Kiran', 'Mahnoor', 'Noor']);
  assert.equal(r.items[0].value, '4 (0 boys, 4 girls)');
  assert.deepEqual(names(run({ q: 'lion' })), ['Abbas', 'Arslan', 'Asad', 'Haider']);
  assert.deepEqual(names(run({ q: 'flowers' })), ['Gul', 'Gulalai', 'Nargis', 'Yasmin']); // plural finds "flower"
});

test('search by name: exact first, other spellings, two words', () => {
  assert.deepEqual(names(run({ q: 'Noor' })), ['Noor', 'Mahnoor']);
  const a = run({ q: 'aisha' });
  assert.equal(names(a)[0], 'Ayesha');
  assert.equal(a.items[1].label, 'Ayesha (also Aisha, Aysha)');
  assert.equal(a.items[1].value, 'alive, living');
  assert.equal(a.items[2].value, 'Arabic, girl');
  assert.equal(names(run({ q: 'abdur rehman' }))[0], 'Abdul Rahman');
  assert.equal(names(run({ q: 'OMAR' }))[0], 'Umar');
});

test('filters: girls of Persian origin starting with M, and boys starting with Z', () => {
  assert.deepEqual(names(run({ gender: 'g', origin: 'Persian', letter: 'm' })), ['Mahnoor', 'Mehwish']);
  assert.deepEqual(names(run({ gender: 'b', letter: 'Z' })), ['Zaid', 'Zain', 'Zakariya', 'Zeeshan', 'Zubair']);
  // a name for either shows for boys and for girls
  assert.ok(names(run({ gender: 'b', q: 'faith' })).includes('Iman'));
  assert.equal(run({ q: 'spaceship' }).items[0].value, '0');
  assert.equal(NAMES.length, 144);
  assert.equal(new Set(NAMES.map(n => n.name)).size, 144);
  assert.equal(find('', {}).length, 144);
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => run({ letter: '1' }), /one letter from A to Z/);
  assert.throws(() => run({ letter: 'ab' }), /one letter from A to Z/);
  assert.throws(() => run({ gender: 'x' }), /Choose a valid choice of boys or girls/);
  assert.throws(() => run({ origin: 'Martian' }), /Choose a valid origin/);
  assert.throws(() => run({ q: '123' }), /English letters/);
  assert.throws(() => run({ q: 'a'.repeat(41) }), /under 40 characters/);
});

test('Yusuf and Joseph agree on origin and meaning; searching either finds both, the exact name first', () => {
  const y = run({ q: 'yousaf' });
  assert.equal(names(y)[0], 'Yusuf');
  assert.equal(y.items[1].value, 'God will increase; the Prophet Joseph');
  assert.equal(y.items[2].value, 'Hebrew, boy');
  assert.deepEqual(names(run({ q: 'joseph' })), ['Joseph', 'Yusuf']);
  // every entry has a gender code and a meaning
  assert.ok(NAMES.every(n => ['b', 'g', 'u'].includes(n.g) && n.meaning && n.origin));
});
