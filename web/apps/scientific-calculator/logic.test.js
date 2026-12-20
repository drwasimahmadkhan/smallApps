const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, evaluate, runLines, fmtNum } = require('./logic.js');
const deg = s => evaluate(s, { deg: true });
const rad = s => evaluate(s, { deg: false });
const run = o => spec.compute(Object.assign({ expr: '1+1', angle: 'deg', sig: '10' }, o));

test('order of operations by hand: -2^2 = -4, 2^3^2 = 2^9 = 512, 2 + 3 * 4 = 14, 6/2(1+2) = 9, 50% of 200 = 100', () => {
  assert.equal(deg('-2^2'), -4);
  assert.equal(deg('2^3^2'), 512);
  assert.equal(deg('2 + 3 * 4'), 14);
  assert.equal(deg('6/2(1+2)'), 9);
  assert.equal(deg('50% * 200'), 100);
  assert.equal(deg('2^-1'), 0.5);
});

test('trig in degrees matches the unit circle: sin 30 = 0.5, cos 60 = 0.5, tan 45 = 1, sin 180 is exactly 0, asin 0.5 = 30', () => {
  assert.equal(fmtNum(deg('sin(30)'), 10), '0.5');
  assert.equal(fmtNum(deg('cos(60)'), 10), '0.5');
  assert.equal(fmtNum(deg('tan(45)'), 10), '1');
  assert.equal(deg('sin(180)'), 0);
  assert.equal(deg('cos(270)'), 0);
  assert.equal(fmtNum(deg('asin(0.5)'), 10), '30');
  assert.equal(fmtNum(rad('sin(pi/6)'), 10), '0.5');
  assert.equal(rad('sin(pi)'), 0);
  assert.equal(fmtNum(rad('sin(30°)'), 10), '0.5'); // a degree sign works in radian mode too
});

test('logs, roots and counting by hand: log 1000 = 3, ln e² = 2, log₂ 8 = 3, ∛-8 = -2, 5! = 120, 5C2 = 10, 10P3 = 720', () => {
  assert.equal(deg('log(1000)'), 3);
  assert.equal(deg('ln(e^2)'), 2);
  assert.equal(fmtNum(deg('log(8, 2)'), 10), '3');
  assert.equal(deg('root(-8, 3)'), -2);
  assert.equal(deg('5!'), 120);
  assert.equal(deg('nCr(5, 2)'), 10);
  assert.equal(deg('nPr(10, 3)'), 720);
  assert.equal(fmtNum(deg('sqrt(2)/2'), 10), '0.7071067812'); // √2/2 = 0.70710678118...
});

test('saved names and ans: r = 2.5 then pi r^2 = 19.63495408 (π × 6.25); ans * 2 doubles the line above', () => {
  const rows = runLines('r = 2.5\npi r^2\nans * 2', true);
  assert.equal(fmtNum(rows[1].value, 10), '19.63495408');
  assert.equal(fmtNum(rows[2].value, 10), '39.26990817');
  const r = run({ expr: 'x = 3\nx^2 + 1' });
  assert.equal(r.items[0].value, '= 10');
  assert.deepEqual(r.table.rows[0], [1, 'x = 3', 'x = 3']);
});

test('defaults: sin30+cos60 = 1, 2^10 = 1,024, log1000 + ln e² = 5, 5!/(10×2) = 6', () => {
  const r = spec.compute({ expr: spec.inputs[0].value, angle: 'deg', sig: '10' });
  assert.deepEqual(r.table.rows.map(x => x[2]), ['1', '1,024', '5', 'r = 2.5', '19.63495408', '0.7071067812', '6']);
  assert.equal(r.items[0].value, '= 6');
});

test('huge and tiny results use powers of ten; 0.1 + 0.2 shows 0.3', () => {
  assert.equal(fmtNum(deg('nCr(1000, 500)'), 4), '2.703 × 10²⁹⁹');
  assert.equal(fmtNum(deg('2^-30'), 4), '9.313 × 10⁻¹⁰');
  assert.equal(fmtNum(deg('0.1 + 0.2'), 10), '0.3');
  assert.equal(run({ expr: '1/3', sig: '3' }).items[0].value, '= 0.333');
});

test('refuses undefined maths with a friendly message instead of a wrong or huge number', () => {
  assert.throws(() => deg('1/0'), /divide by zero/);
  assert.throws(() => deg('tan(90)'), /undefined/);
  assert.throws(() => rad('tan(pi/2)'), /undefined/);
  assert.throws(() => deg('sqrt(-4)'), /not a real number/);
  assert.throws(() => deg('(-8)^(1/3)'), /not a real number/);
  assert.throws(() => deg('ln(0)'), /greater than 0/);
  assert.throws(() => deg('asin(2)'), /-1 to 1/);
  assert.throws(() => deg('171!'), /170/);
  assert.throws(() => deg('10^400'), /too large/);
});

test('refuses typing mistakes and bad settings, naming the line', () => {
  assert.throws(() => run({ expr: '' }), /Type an expression/);
  assert.throws(() => run({ expr: '2 +' }), /ends too early/);
  assert.throws(() => run({ expr: '(1+2' }), /not closed/);
  assert.throws(() => run({ expr: '1,000 + 1' }), /comma/);
  assert.throws(() => run({ expr: '2 + 2\nsin 30' }), /Line 2 .*brackets/);
  assert.throws(() => run({ expr: 'foo(2)' }), /not a known function/);
  assert.throws(() => run({ expr: 'pi = 3' }), /built-in name/);
  assert.throws(() => run({ expr: '1.2.3' }), /not a number/);
  assert.throws(() => run({ sig: '0' }), /at least 1/);
  assert.throws(() => run({ angle: 'grad' }), /Choose a valid angle unit/);
  assert.throws(() => run({ expr: '('.repeat(200) + '1' + ')'.repeat(200) }), /nested too deeply/);
});
