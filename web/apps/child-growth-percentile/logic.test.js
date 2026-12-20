const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');

const near = (a, b, tol, msg) => assert.ok(Math.abs(a - b) <= tol, `${msg || ''} expected ${b}, got ${a}`);

test('WHO tables are complete: 61 monthly rows for weight, 25 length rows and 37 height rows, both sexes', () => {
  for (const sex of ['boy', 'girl']) {
    assert.equal(app.TABLES[sex].wfa.length, 61);
    assert.equal(app.TABLES[sex].length.length, 25);
    assert.equal(app.TABLES[sex].height.length, 37);
    // WHO: at 24 months the height median is exactly 0.7 cm below the length median
    near(app.TABLES[sex].length[24].m - app.TABLES[sex].height[0].m, 0.7, 1e-9);
  }
  // Published WHO L, M, S at birth (weight-for-age) and the length medians at birth
  assert.deepEqual(app.TABLES.boy.wfa[0], { l: 0.3487, m: 3.3464, s: 0.14602 });
  assert.deepEqual(app.TABLES.girl.wfa[0], { l: 0.3809, m: 3.2322, s: 0.14171 });
  assert.equal(app.TABLES.boy.length[0].m, 49.8842);
  assert.equal(app.TABLES.girl.length[0].m, 49.1477);
});

test('boy at 4 years (1461 days = exactly 48 months): WHO medians give z = 0 and the WHO 3rd/97th percentiles', () => {
  const r = app.spec.compute({ sex: 'boy', dob: '2020-01-01', date: '2024-01-01', weight: '16.3489', height: '103.3273', method: 'standing' });
  assert.match(r.items[0].value, /^4 y 0 m 0 d \(1,461 days, 48\.0 months\)/);
  assert.equal(r.items[1].value, '16.349 kg: 50th percentile, z = 0.00');
  assert.equal(r.items[3].label, 'Height-for-age');
  assert.match(r.items[3].value, /50th percentile, z = 0\.00$/);
  // WHO weight-for-age boys 48 months: P3 12.9, P50 16.3, P97 20.9 kg; -2 SD 12.7, +2 SD 21.2 (worked by hand from L -0.1131, M 16.3489, S 0.12759)
  // WHO height-for-age boys 48 months: P3 95.4, P97 111.2 cm; -2 SD 94.9, +2 SD 111.7 (M 103.3273, S 0.04059)
  const row = name => r.table.rows.find(x => x[0] === name);
  assert.deepEqual(row('3rd percentile'), ['3rd percentile', '12.9', '95.4']);
  assert.deepEqual(row('50th percentile (median)'), ['50th percentile (median)', '16.3', '103.3']);
  assert.deepEqual(row('97th percentile'), ['97th percentile', '20.9', '111.2']);
  assert.deepEqual(row('−2 SD (WHO cut-off)'), ['−2 SD (WHO cut-off)', '12.7', '94.9']);
  assert.deepEqual(row('+2 SD'), ['+2 SD', '21.2', '111.7']);
  assert.equal(r.table.columns[2], 'Height, standing (cm)');
});

test('girls: WHO published SD values at birth, 12 and 60 months come back from the LMS curve', () => {
  const g = app.TABLES.girl;
  const one = x => Math.round(x * 10) / 10;
  // Weight-for-age girls (WHO SD tables): birth -2 SD 2.4, +2 SD 4.2; 60 months -2 SD 13.7, median 18.2, +2 SD 24.9
  assert.equal(one(app.valueAt(g.wfa[0], -2)), 2.4);
  assert.equal(one(app.valueAt(g.wfa[0], 2)), 4.2);
  assert.equal(one(app.valueAt(g.wfa[60], -2)), 13.7);
  assert.equal(one(app.valueAt(g.wfa[60], 0)), 18.2);
  assert.equal(one(app.valueAt(g.wfa[60], 2)), 24.9);
  // Length-for-age girls 12 months: -2 SD 68.9, +2 SD 79.2; height 60 months: -2 SD 99.9, +2 SD 118.9
  assert.equal(one(app.valueAt(g.length[12], -2)), 68.9);
  assert.equal(one(app.valueAt(g.length[12], 2)), 79.2);
  assert.equal(one(app.valueAt(g.height[36], -2)), 99.9);
  assert.equal(one(app.valueAt(g.height[36], 2)), 118.9);
});

test('hand-checked z-scores: 2.5 kg newborn boy, and a 5.5 kg newborn boy past +3 SD (WHO restricted LMS rule)', () => {
  // ((2.5 / 3.3464)^0.3487 - 1) / (0.3487 x 0.14602) = -1.899 (by hand); normal curve: 2.88% -> 3rd percentile
  const a = app.assess('boy', 0, 2.5, null, 'lying');
  near(a.weightZ, -1.899, 0.001, 'z');
  near(app.normalCdf(a.weightZ) * 100, 2.88, 0.01, 'percentile');
  // Plain LMS gives 3.715; WHO: 3 + (5.5 - SD3) / (SD3 - SD2) with SD3 = 5.0307, SD2 = 4.4194 -> 3.768
  near(app.lmsZ(app.TABLES.boy.wfa[0], 5.5), 3.715, 0.001, 'raw z');
  near(app.weightZ(app.TABLES.boy.wfa[0], 5.5), 3.768, 0.002, 'adjusted z');
});

test('lying vs standing: 0.7 cm added under 2 years when measured standing, taken off from 2 years when measured lying', () => {
  const young = app.assess('girl', 365, null, 72, 'standing');
  assert.equal(young.standingTable, false);
  assert.equal(young.heightUsed, 72.7);
  const old = app.assess('boy', 1461, null, 104, 'lying');
  assert.equal(old.heightUsed, 103.3);
  // (103.3 - 103.3273) / (103.3273 x 0.04059) = -0.0065 (by hand)
  near(old.heightZ, -0.0065, 0.0002);
  // the switch is at 731 days: 730 days uses the length table, 731 the height table
  assert.equal(app.assess('boy', 730, null, 87, 'lying').standingTable, false);
  assert.equal(app.assess('boy', 731, null, 87, 'standing').standingTable, true);
  const r = app.spec.compute({ sex: 'girl', dob: '2025-01-01', date: '2026-01-01', weight: '', height: '72', method: 'standing' });
  assert.match(r.items[1].value, /72 \+ 0\.7 = 72\.7 cm used as lying length/);
  assert.equal(r.table.columns[2], 'Length, lying (cm)');
});

test('ages between months use straight-line steps between WHO monthly values; percentile wording', () => {
  const half = app.lmsAt(app.TABLES.boy.wfa, 0.5 * app.DAYS_PER_MONTH);
  near(half.m, (3.3464 + 4.4709) / 2, 1e-9);
  near(half.l, (0.3487 + 0.2297) / 2, 1e-9);
  near(app.normalCdf(1.959964), 0.975, 1e-6);
  near(app.normalCdf(-1), 0.158655, 1e-6);
  assert.equal(app.percentileText(0), '50th percentile');
  assert.equal(app.percentileText(-1.2265), '11th percentile');
  assert.equal(app.percentileText(-0.8064), '21st percentile');
  assert.equal(app.percentileText(-4), 'below the 0.1st percentile');
  assert.equal(app.percentileText(2.5758), '99.5th percentile');
});

test('WHO categories and the not-a-diagnosis note', () => {
  // Boy, 1 year (365 days): WHO weight-for-age -3 SD is 6.9 kg, so 6.5 kg is severely underweight
  const r = app.spec.compute({ sex: 'boy', dob: '2024-03-01', date: '2025-03-01', weight: '6.5', height: '', method: 'lying' });
  assert.match(r.items[2].value, /^Severely underweight/);
  const s = app.spec.compute({ sex: 'girl', dob: '2022-01-01', date: '2025-01-01', weight: '', height: '86', method: 'standing' });
  // Girl 3 years (1096 days): WHO height -2 SD 87.4 cm, -3 SD 83.6 cm, so 86 cm is stunted
  assert.match(s.items[2].value, /^Stunted/);
  assert.match(r.note, /not a diagnosis/);
  assert.match(r.note, /WHO Child Growth Standards \(2006\)/);
  assert.match(r.note, /0\.7 cm/);
});

test('bad input is refused with a friendly message', () => {
  const base = { sex: 'girl', dob: '2024-06-15', date: '2026-12-15', weight: '12', height: '88', method: 'standing' };
  assert.throws(() => app.spec.compute({ ...base, weight: 'abc' }), /valid number for Weight/);
  assert.throws(() => app.spec.compute({ ...base, weight: '3200' }), /kilograms/);
  assert.throws(() => app.spec.compute({ ...base, height: '0.85' }), /centimetres/);
  assert.throws(() => app.spec.compute({ ...base, weight: '', height: ' ' }), /Enter the weight/);
  assert.throws(() => app.spec.compute({ ...base, date: '2024-06-01' }), /before the date of birth/);
  assert.throws(() => app.spec.compute({ ...base, date: '2029-06-16' }), /birth to 5 years/);
  assert.throws(() => app.spec.compute({ ...base, dob: '2024-02-30' }), /not a real calendar date/);
  assert.throws(() => app.spec.compute({ ...base, sex: 'other' }), /Choose a valid sex/);
  assert.throws(() => app.spec.compute({ ...base, method: 'sitting' }), /Choose a valid way/);
  // a typed measurement far outside WHO's plausible range is flagged, not silently scored
  const r = app.spec.compute({ ...base, weight: '55' });
  assert.match(r.note, /check the weight/);
});
