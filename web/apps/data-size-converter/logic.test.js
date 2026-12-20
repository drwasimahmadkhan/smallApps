const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, duration, UNITS } = require('./logic.js');
const run = (value, from, to, mbps) => spec.compute({ value, from, to, mbps: mbps || '100' });

test('defaults: a 1 TB drive shows as 931.32257 GiB (1e12 / 1024^3)', () => {
  const r = run('1', 'TB', 'GiB');
  assert.deepEqual(r.items[0], { label: 'GiB (binary)', value: '931.32257' });
  assert.equal(r.items[1].value, '22 h 13 min 20 s'); // 8e12 bits / 100e6 bit/s = 80,000 s
});
test('bits and bytes: 1 KiB = 1,024 B, 8 bits = 1 byte, 1 Gb = 125 MB', () => {
  assert.equal(run('1', 'KiB', 'B').items[0].value, '1,024');
  assert.equal(run('8', 'b', 'B').items[0].value, '1');
  assert.equal(run('1', 'Gb', 'MB').items[0].value, '125');
  assert.equal(new Set(UNITS.map(u => u.id)).size, UNITS.length);
});
test('download time: 700 MB at 8 Mbps = 700 s = 11 min 40 s', () => {
  assert.equal(run('700', 'MB', 'MiB', '8').items[1].value, '11 min 40 s');
  assert.equal(duration(0.2), 'Under 1 second');
  assert.equal(duration(90061), '1 d 1 h 1 min 1 s');
});
test('rejects negative, text, zero speed, overflow and unknown units', () => {
  assert.throws(() => run('-1', 'GB', 'MB'), /at least 0/);
  assert.throws(() => run('big', 'GB', 'MB'), /valid number/);
  assert.throws(() => run('1', 'GB', 'MB', '0'), /greater than 0/);
  assert.throws(() => run('1e300', 'PiB', 'b'), /too large/);
  assert.throws(() => run('1', 'GB', 'EB'), /convert to/);
});
test('1 GiB = 1.073741824 GB; 1 PB at 1 Mbps takes more than 100 years; 0 bytes is instant', () => {
  assert.equal(run('1', 'GiB', 'GB').items[0].value, '1.0737418');
  assert.equal(run('1', 'PB', 'B', '1').items[1].value, 'More than 100 years'); // 8e15 s
  assert.equal(run('0', 'GB', 'MB').items[1].value, 'Under 1 second');
});
test('kilobits: 1 Mb = 1,000 kb; 1 KiB = 8,192 bits = 8.192 kb', () => {
  assert.equal(run('1', 'Mb', 'kb').items[0].value, '1,000');
  assert.equal(run('1', 'KiB', 'kb').items[0].value, '8.192');
  assert.throws(() => run('1,5', 'kb', 'B'), /Commas/);
});
