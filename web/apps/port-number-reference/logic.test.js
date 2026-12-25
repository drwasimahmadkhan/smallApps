const test = require('node:test');
const assert = require('node:assert/strict');
const { search, parseQuery, portClass, PORTS, spec } = require('./logic.js');
const svc = (q, p, c) => search(q, p || 'any', c || 'all').rows.map(r => r[0] + '/' + r[1]);

test('well-known ports match the IANA registry', () => {
  const find = (p, pr) => PORTS.find(r => r[0] === p && r[1] === pr)[2];
  assert.equal(find(22, 'TCP'), 'SSH');
  assert.equal(find(443, 'TCP'), 'HTTPS');
  assert.equal(find(3306, 'TCP'), 'MySQL / MariaDB');
  assert.equal(find(5432, 'TCP'), 'PostgreSQL');
  assert.equal(find(3389, 'TCP/UDP'), 'Remote Desktop (RDP)');
  assert.equal(find(587, 'TCP'), 'SMTP submission');
  assert.equal(find(123, 'UDP'), 'NTP');
  // every port is in range and the list has no duplicate port+protocol pair
  assert.ok(PORTS.every(r => Number.isInteger(r[0]) && r[0] >= 0 && r[0] <= 65535));
  assert.equal(new Set(PORTS.map(r => r[0] + r[1])).size, PORTS.length);
});

test('search by number, range and name, with protocol filter', () => {
  assert.deepEqual(svc('443'), ['443/TCP', '443/UDP']);
  assert.deepEqual(svc('443', 'UDP'), ['443/UDP']);
  assert.deepEqual(svc('53', 'TCP'), ['53/TCP/UDP']);
  assert.deepEqual(svc('8000-8100'), ['8000/TCP', '8080/TCP', '8086/TCP']);
  assert.deepEqual(svc('postgres'), ['5432/TCP']);
  assert.deepEqual(svc('mikrotik api'), ['8728/TCP', '8729/TCP']);
  assert.deepEqual(svc('', 'any', 'vpn'), ['500/UDP', '1194/UDP', '1701/UDP', '1723/TCP', '4500/UDP', '51820/UDP']);
});

test('port classes follow RFC 6335 boundaries', () => {
  assert.match(portClass(1023), /^System/);
  assert.match(portClass(1024), /^Registered/);
  assert.match(portClass(49151), /^Registered/);
  assert.match(portClass(49152), /^Dynamic/);
  const r = spec.compute({ q: '12345', proto: 'any', cat: 'all' });
  assert.equal(r.items[0].value, 'not in this list of common ports');
  assert.match(r.items[2].value, /^Registered/);
});

test('defaults show PostgreSQL', () => {
  const d = {}; spec.inputs.forEach(i => { d[i.id] = i.value; });
  const r = spec.compute(d);
  assert.equal(r.items[0].label, 'Port 5432');
  assert.equal(r.items[0].value, 'PostgreSQL (TCP)');
  assert.deepEqual(r.table.rows[0].slice(0, 3), [5432, 'TCP', 'PostgreSQL']);
});

test('refuses bad ports and ranges with friendly messages', () => {
  assert.throws(() => parseQuery('70000'), /at most 65535/);
  assert.throws(() => parseQuery('9000-8000'), /end of the range/);
  assert.throws(() => parseQuery('-5'), /not a port number/);
  assert.throws(() => parseQuery('80.5'), /not a port number/);
  assert.throws(() => search('80', 'ICMP', 'all'), /TCP, UDP or any/);
  assert.deepEqual(svc('no such service'), []);
});
test('a range that crosses from registered into dynamic ports says so', () => {
  const kind = q => spec.compute({ q, proto: 'any', cat: 'all' }).items.find(i => i.label === 'Range type').value;
  // Registered ports end at 49151 (RFC 6335).
  assert.match(kind('49000-50000'), /registered ports \(1024-49151\).*dynamic ports/);
  assert.match(kind('0-65535'), /system ports.*registered.*dynamic ports/);
  assert.match(kind('8000-8100'), /^Registered \(user\) port, 1024-49151$/);
});
