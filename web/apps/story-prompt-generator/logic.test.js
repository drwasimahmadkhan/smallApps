const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const base = { genre: 'any', place: 'both', count: '3', challenge: false, seed: '2024' };
const run = o => app.spec.compute(Object.assign({}, base, o));

test('combinations by hand: 8 characters x 8 goals x 6 twists x 10 settings = 3,840 for one kind', () => {
  assert.equal(app.combinations('mystery', 'world'), 3840);
  assert.equal(app.combinations('any', 'both'), 7 * 8 * 8 * 6 * 20); // 53,760
  assert.equal(run({}).items[2].value, '53,760');
  assert.equal(run({ challenge: true, genre: 'comedy', place: 'pakistan' }).items[2].value, '38,400'); // 3,840 x 10 challenges
});
test('the same seed gives the same set; the prompt reads as a sentence', () => {
  const a = run({}), b = run({});
  assert.equal(a.text, b.text);
  assert.match(a.items[0].value, /^An? [a-z].* in .+\. Twist: .+\.$/);
  assert.match(a.items[3].value, /^2024 \(same seed/);
});
test('within a set nothing repeats until a list runs out; a mix uses a different kind each time', () => {
  const r = app.generate({ genre: 'fantasy', place: 'world', count: '10', challenge: false, seed: '5' }).out;
  assert.equal(new Set(r.slice(0, 8).map(p => p.character)).size, 8);
  assert.equal(new Set(r.slice(0, 8).map(p => p.goal)).size, 8);
  assert.equal(new Set(r.map(p => p.setting)).size, 10);
  assert.equal(r[8].character, r[0].character); // 8 characters, so the 9th starts the list again
  const mix = app.generate({ genre: 'any', place: 'both', count: '7', challenge: false, seed: '9' }).out;
  assert.equal(new Set(mix.map(p => p.genre)).size, 7);
});
test('"An" before a vowel; challenges only when asked; Pakistan settings only when chosen', () => {
  const all = app.generate({ genre: 'fantasy', place: 'pakistan', count: '8', challenge: true, seed: '1' }).out;
  const ap = all.find(p => p.character === 'apprentice mapmaker');
  assert.ok(ap.text.startsWith('An apprentice mapmaker in '));
  assert.ok(all.every(p => app.SETTINGS.pakistan.includes(p.setting) && app.CHALLENGES.includes(p.challenge)));
  assert.ok(!run({}).text.includes('Challenge:'));
  assert.equal(run({ challenge: true }).table.columns.length, 7);
});
test('a blank seed gives a fresh set and shows its seed', () => {
  assert.match(run({ seed: '' }).items[3].value, /^\d+ \(type it in the seed box/);
});
test('refuses bad counts, seeds and choices with a friendly message', () => {
  assert.throws(() => run({ count: '11' }), /at most 10/);
  assert.throws(() => run({ count: '0' }), /at least 1/);
  assert.throws(() => run({ count: 'three' }), /valid number for How many prompts/);
  assert.throws(() => run({ seed: '-4' }), /seed must be a whole number/);
  assert.throws(() => run({ seed: '99999999999' }), /at most 4294967295/);
  assert.throws(() => run({ genre: 'romance' }), /valid kind of story/);
  assert.throws(() => run({ place: 'moon' }), /valid setting/);
});
