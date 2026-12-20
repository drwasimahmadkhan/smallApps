const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, parseSize, human } = require('./logic.js');
const run = o => spec.compute(Object.assign({ sizes: '1 GB', kb: 'dec', unit: 'auto', capacity: '' }, o));

test('a 1 TB drive is 931.32 GiB and a 500 GB drive 465.66 GiB (1e12 / 1024^3, 5e11 / 1024^3)', () => {
  const r = run({ sizes: '1 TB\n500 GB' });
  assert.deepEqual(r.table.rows[0], ['', '1 TB', '1,000,000,000,000', '1 TB', '931.32 GiB']);
  assert.equal(r.table.rows[1][4], '465.66 GiB');
  assert.equal(r.items[0].value, '1,500,000,000,000 bytes');
  assert.equal(r.items[1].value, '1.5 TB');
});

test('binary mode: plain 1 GB means 1,073,741,824 bytes = 1.07 GB decimal; KiB is always 1024', () => {
  const r = run({ sizes: '1 GB', kb: 'bin' });
  assert.equal(r.items[0].value, '1,073,741,824 bytes');
  assert.equal(r.items[1].value, '1.07 GB');
  assert.equal(r.items[2].value, '1 GiB');
  assert.equal(parseSize('3 KiB', false, 'x').bytes, 3072);
  assert.equal(parseSize('2 megabytes', false, 'x').bytes, 2000000);
});

test('defaults total 4,398,007,936 bytes and fit a 16 GB stick with 11.6 GB spare', () => {
  // 1.4e9 + 850e6 + 2 x 1,073,741,824 + 524,288
  const r = run({ sizes: 'Movie: 1.4 GB\nPhotos: 850 MB\nBackup: 2 GiB\nNotes: 524288', capacity: '16 GB' });
  assert.equal(r.items[0].value, '4,398,007,936 bytes');
  assert.equal(r.items[1].value, '4.4 GB');
  assert.equal(r.items[2].value, '4.1 GiB');
  assert.equal(r.items[4].value, 'Yes, 11.6 GB spare (27.5% used)');
  assert.equal(r.table.rows[2][0], 'Backup');
  assert.equal(run({ sizes: '20 GB', capacity: '16 GB' }).items[4].value, 'No, 4 GB too much');
});

test('fixed unit and fractions: 1 GiB in MB = 1,073.74 MB; 0.1 KiB is about 102 bytes', () => {
  const r = run({ sizes: '1 GiB', unit: '2' });
  assert.equal(r.items[1].value, '1,073.74 MB');
  assert.equal(r.items[2].value, '1,024 MiB');
  assert.equal(run({ sizes: '0.1 KiB' }).table.rows[0][2], '≈ 102');
  assert.equal(human(0, false), '0 B');
  assert.equal(human(999, false), '999 B');
  assert.equal(human(1000, false), '1 KB');
  assert.equal(human(1, false, 4), '< 0.000001 TB');
});

test('refuses bad sizes, bits, unknown units and huge totals', () => {
  assert.throws(() => run({ sizes: 'lots' }), /Line 1: write a size/);
  assert.throws(() => run({ sizes: '1 GB\n5 XB' }), /Line 2: unknown unit "XB"/);
  assert.throws(() => run({ sizes: '100 Mbps' }), /bits/);
  assert.throws(() => run({ sizes: '-5 MB' }), /write a size/);
  assert.throws(() => run({ sizes: '20 PB' }), /too large/);
  assert.throws(() => run({ sizes: '   ' }), /at least one size/);
  assert.throws(() => run({ capacity: '0 GB' }), /more than 0/);
});
