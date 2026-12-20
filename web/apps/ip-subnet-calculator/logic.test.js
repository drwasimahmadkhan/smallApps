const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, parseIp, parsePrefix, subnet, toIp } = require('./logic.js');

const val = (r, label) => r.items.find(i => i.label === label).value;

test('192.168.1.10/24: network .0, broadcast .255, hosts .1-.254 (254)', () => {
  const r = spec.compute({ addr: '192.168.1.10/24', mask: '', split: '' });
  assert.equal(val(r, 'Network address'), '192.168.1.0/24');
  assert.equal(val(r, 'Broadcast address'), '192.168.1.255');
  assert.equal(val(r, 'Usable host range'), '192.168.1.1 – 192.168.1.254');
  assert.equal(val(r, 'Usable hosts'), '254');
  assert.equal(val(r, 'Wildcard mask'), '0.0.0.255');
  assert.equal(val(r, 'Address type'), 'Private (RFC 1918), class C');
});

test('10.0.0.77/27 (blocks of 32): network 10.0.0.64, broadcast 10.0.0.95, 30 hosts; mask given separately', () => {
  const r = spec.compute({ addr: '10.0.0.77', mask: '255.255.255.224', split: '' });
  assert.equal(val(r, 'Network address'), '10.0.0.64/27');
  assert.equal(val(r, 'Broadcast address'), '10.0.0.95');
  assert.equal(val(r, 'Usable host range'), '10.0.0.65 – 10.0.0.94');
  assert.equal(val(r, 'Your address'), '10.0.0.77 is host number 13 in this network');
  assert.equal(val(r, 'Mask in binary'), '11111111.11111111.11111111.11100000');
});

test('/12, /31, /32 and /0', () => {
  const b = subnet(parseIp('172.20.5.4', 'x'), 12);
  assert.equal(toIp(b.network), '172.16.0.0');
  assert.equal(toIp(b.broadcast), '172.31.255.255');
  assert.equal(b.usable, 1048574); // 2^20 - 2
  const p31 = subnet(parseIp('10.1.1.1', 'x'), 31);
  assert.equal(p31.usable, 2);
  assert.equal(toIp(p31.first), '10.1.1.0');
  assert.equal(subnet(parseIp('8.8.8.8', 'x'), 32).usable, 1);
  const all = subnet(parseIp('8.8.8.8', 'x'), 0);
  assert.equal(all.size, 4294967296);
  assert.equal(toIp(all.broadcast), '255.255.255.255');
});

test('splitting a /26 into /28s gives 4 subnets of 16', () => {
  const r = spec.compute({ addr: '192.168.10.77/26', mask: '', split: '28' });
  assert.equal(r.table.rows.length, 4);
  assert.deepEqual(r.table.rows[1], [2, '192.168.10.80/28', '192.168.10.81 – 192.168.10.94', '192.168.10.95', '14']);
  assert.equal(parsePrefix('/24'), 24);
  assert.equal(parsePrefix('255.255.252.0'), 22);
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => spec.compute({ addr: '300.1.1.1/24', mask: '', split: '' }), /between 0 and 255/);
  assert.throws(() => spec.compute({ addr: '10.0.0/24', mask: '', split: '' }), /four numbers/);
  assert.throws(() => spec.compute({ addr: '10.0.0.1/33', mask: '', split: '' }), /between 0 and 32/);
  assert.throws(() => spec.compute({ addr: '10.0.0.1', mask: '255.0.255.0', split: '' }), /not valid/);
  assert.throws(() => spec.compute({ addr: '10.0.0.1/24', mask: '', split: '20' }), /bigger than this/);
  assert.throws(() => spec.compute({ addr: '2001:db8::1/64', mask: '', split: '' }), /IPv4/);
  assert.throws(() => spec.compute({ addr: '10.0.0.1', mask: '', split: '' }), /Add a prefix/);
});
