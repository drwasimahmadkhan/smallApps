const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, solve } = require('./logic.js');
const run = (formula, known, g) => spec.compute({ formula, known, g: g === undefined ? '9.81' : g });

test('speed by hand: 120 km in 1.5 h = 80 km/h = 120,000 m / 5,400 s = 22.22 m/s', () => {
  const r = run('speed', 'd = 120 km\nt = 1.5 h');
  assert.equal(r.items[0].value, '22.22 m/s');
  assert.match(r.items[1].value, /^80 km\/h · 49\.71 mph$/); // 80 / 1.609344 = 49.71
  assert.match(r.text, /v = \(120,000\) \/ \(5,400\) = 22\.2222 m\/s/);
  // and the other way round: 80 km/h for 45 min covers 60 km
  assert.equal(run('speed', 'v = 80 km/h\nt = 45 min').table.rows.find(x => x[0] === 'km')[1], '60');
});

test('energy by hand: car of 1,200 kg at 72 km/h (20 m/s) has ½ × 1200 × 400 = 240,000 J; back from 240 kJ gives 20 m/s', () => {
  assert.equal(run('ke', 'm = 1200 kg\nv = 72 km/h').items[0].value, '240,000 J');
  assert.equal(run('ke', 'KE = 240 kJ\nm = 1200').items[0].value, '20 m/s');
  assert.equal(run('ke', 'KE = 240 kJ\nv = 20').items[0].value, '1,200 kg');
  // PE = 50 × 9.81 × 10 = 4,905 J; on the Moon with g = 1.62: 810 J
  assert.equal(run('pe', 'm = 50\nh = 10').items[0].value, '4,905 J');
  assert.equal(run('pe', 'm = 50\nh = 10', '1.62').items[0].value, '810 J');
  assert.equal(run('pe', 'PE = 4905\nm = 50').items[0].value, '10 m');
});

test('force, acceleration, power and momentum by hand', () => {
  assert.equal(run('force', 'm = 1500 kg\na = 2').items[0].value, '3,000 N');
  assert.equal(run('accel', 'u = 0\nv = 100 km/h\nt = 8 s').items[0].value, '3.472 m/s²'); // 27.78 / 8
  assert.equal(run('accel', 'u = 20\nv = 0\na = -5').items[0].value, '4 s');
  assert.equal(run('power', 'W = 1 kWh\nt = 30 min').items[0].value, '2,000 W');
  assert.equal(run('powerv', 'P = 100 hp\nv = 120 km/h').items[0].value, '2,237 N'); // 74,570 W / 33.33 m/s
  const p = run('momentum', 'm = 0.16 kg\nv = 40 m/s');
  assert.deepEqual([p.items[0].label, p.items[0].value], ['p (momentum)', '6.4 kg·m/s']);
  assert.equal(run('work', 'F = 50 N\nd = 3 m').items[0].value, '150 J');
});

test('solve() works in SI directly and needs exactly one unknown', () => {
  assert.equal(solve('speed', { d: 100, t: 20 }).value, 5);
  assert.throws(() => solve('speed', { d: 100, t: 20, v: 5 }), /leave out the one/);
  assert.throws(() => solve('speed', { d: 100 }), /v and t are both missing/);
});

test('refuses impossible physics and division by zero with a reason', () => {
  assert.throws(() => run('speed', 'd = 10\nt = 0'), /Time must be greater than 0/);
  assert.throws(() => run('force', 'm = -2\na = 3'), /Mass must be greater than 0/);
  assert.throws(() => run('speed', 'd = 10\nv = 0'), /dividing by zero/);
  assert.throws(() => run('ke', 'KE = -5\nm = 2'), /cannot be negative/);
  assert.throws(() => run('accel', 'u = 20\nv = 0\na = 5'), /time of -4 s, which is impossible/);
  assert.throws(() => run('pe', 'PE = 100\nh = 0'), /dividing by zero/);
});

test('refuses unknown names, units and unreadable numbers', () => {
  assert.throws(() => run('speed', ''), /Type the values you know/);
  assert.throws(() => run('speed', 'x = 1'), /"x" is not in v = d \/ t/);
  assert.throws(() => run('speed', 'd = 10 parsecs\nt = 2'), /not a unit of length/);
  assert.throws(() => run('force', 'F = 10 mN\na = 2'), /not a unit of force/); // never read as MN
  assert.throws(() => run('speed', 'd = ten'), /not understood/);
  assert.throws(() => run('speed', 'd = 1,0\nt = 2'), /Commas/);
  assert.throws(() => run('speed', 'd = 5\nd = 6'), /given twice/);
  assert.throws(() => run('speed', 'd = 1e20\nt = 1'), /at most/);
  assert.throws(() => run('speed', 'd = 5', '0'), /greater than 0/);
  assert.throws(() => run('magic', 'd = 5'), /Choose a valid formula/);
});
