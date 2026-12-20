(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'ip-subnet-calculator',
    name: 'IP Subnet Calculator',
    tagline: 'Network, broadcast and host range from CIDR',
    features: ['IPv4 address with /prefix or a dotted subnet mask', 'Network, broadcast, first and last host, host count, wildcard mask',
      'Handles /31 point-to-point links and /32 single hosts', 'Splits a network into smaller subnets']
  };

  function parseIp(s, label) {
    const t = String(s || '').trim();
    const m = /^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$/.exec(t);
    if (!m) L.fail(`Enter ${label} as four numbers 0-255 separated by dots, like 192.168.1.10.`);
    const o = m.slice(1).map(Number);
    if (o.some(x => x > 255)) L.fail(`Each part of ${label} must be between 0 and 255.`);
    if (m.slice(1).some(x => x.length > 1 && x[0] === '0')) L.fail(`Remove leading zeros from ${label} (they are ambiguous).`);
    return ((o[0] << 24) | (o[1] << 16) | (o[2] << 8) | o[3]) >>> 0;
  }

  const toIp = n => [n >>> 24, (n >>> 16) & 255, (n >>> 8) & 255, n & 255].join('.');
  const maskOf = p => (p === 0 ? 0 : (0xFFFFFFFF << (32 - p)) >>> 0);
  const bin = n => [24, 16, 8, 0].map(s => ((n >>> s) & 255).toString(2).padStart(8, '0')).join('.');

  /** Prefix from "24", "/24" or a dotted mask like 255.255.255.0. */
  function parsePrefix(s) {
    const t = String(s || '').trim().replace(/^\//, '');
    if (/^\d{1,2}$/.test(t)) {
      const p = Number(t);
      if (p > 32) L.fail('The prefix length must be between 0 and 32.');
      return p;
    }
    if (t.includes('.')) {
      const m = parseIp(t, 'the subnet mask');
      const inv = (~m) >>> 0;
      if ((inv & (inv + 1)) !== 0) L.fail('That subnet mask is not valid: its 1 bits must all come first (like 255.255.255.0).');
      let p = 0; for (let x = m; x; x = (x << 1) >>> 0) p++;
      return p;
    }
    L.fail('Enter the prefix as a number from 0 to 32 (like 24) or a mask (like 255.255.255.0).');
  }

  /** Accepts "a.b.c.d/p", or the address with the prefix given separately. */
  function parseInput(addr, prefix) {
    const s = String(addr || '').trim();
    if (s.includes(':')) L.fail('This calculator is for IPv4 addresses only.');
    if (s.includes('/')) {
      const [ip, p] = s.split('/');
      return { ip: parseIp(ip, 'the IP address'), prefix: parsePrefix(p) };
    }
    if (String(prefix || '').trim() === '') L.fail('Add a prefix like /24 after the address, or fill in the mask box.');
    return { ip: parseIp(s, 'the IP address'), prefix: parsePrefix(prefix) };
  }

  function subnet(ip, prefix) {
    const mask = maskOf(prefix);
    const network = (ip & mask) >>> 0;
    const size = Math.pow(2, 32 - prefix);
    const broadcast = (network + size - 1) >>> 0;
    let first, last, usable;
    if (prefix === 32) { first = last = network; usable = 1; }
    else if (prefix === 31) { first = network; last = broadcast; usable = 2; }
    else { first = network + 1; last = broadcast - 1; usable = size - 2; }
    return { mask, wildcard: (~mask) >>> 0, network, broadcast, first, last, size, usable };
  }

  function kind(ip) {
    const a = ip >>> 24, b = (ip >>> 16) & 255;
    if (a === 10 || (a === 172 && b >= 16 && b <= 31) || (a === 192 && b === 168)) return 'Private (RFC 1918)';
    if (a === 127) return 'Loopback';
    if (a === 169 && b === 254) return 'Link-local';
    if (a === 100 && b >= 64 && b <= 127) return 'Shared carrier-grade NAT (RFC 6598)';
    if (a >= 224 && a <= 239) return 'Multicast';
    if (a >= 240) return 'Reserved';
    if (a === 0) return '"This network" (0.0.0.0/8)';
    return 'Public';
  }

  function cls(ip) { const a = ip >>> 24; return a < 128 ? 'A' : a < 192 ? 'B' : a < 224 ? 'C' : a < 240 ? 'D (multicast)' : 'E (reserved)'; }

  const spec = {
    inputs: [
      { id: 'addr', label: 'IP address (with /prefix)', type: 'text', value: '192.168.10.77/26', placeholder: '10.0.0.5/24' },
      { id: 'mask', label: 'Or subnet mask / prefix (if not given above)', type: 'text', value: '', placeholder: '255.255.255.0 or 24' },
      { id: 'split', label: 'Split into subnets of prefix (optional)', type: 'number', value: '28', help: 'For example 28 to list every /28 inside the network.' }
    ],
    compute(v) {
      const { ip, prefix } = parseInput(v.addr, v.mask);
      const r = subnet(ip, prefix);
      const items = [
        { label: 'Network address', value: `${toIp(r.network)}/${prefix}`, highlight: true },
        { label: 'Broadcast address', value: prefix >= 31 ? 'None (' + (prefix === 32 ? 'single host' : 'point-to-point link, RFC 3021') + ')' : toIp(r.broadcast) },
        { label: 'Usable host range', value: `${toIp(r.first)} – ${toIp(r.last)}` },
        { label: 'Usable hosts', value: L.fmt(r.usable, 0) },
        { label: 'Total addresses', value: L.fmt(r.size, 0) },
        { label: 'Subnet mask', value: toIp(r.mask) },
        { label: 'Wildcard mask', value: toIp(r.wildcard) },
        { label: 'Mask in binary', value: bin(r.mask) },
        { label: 'Address type', value: `${kind(ip)}, class ${cls(ip)}` }
      ];
      if (ip !== r.network && prefix < 31) items.splice(1, 0, { label: 'Your address', value: ip === r.broadcast ? `${toIp(ip)} is the broadcast address` : `${toIp(ip)} is host number ${L.fmt(ip - r.network, 0)} in this network` });
      let table;
      const sp = String(v.split === undefined || v.split === null ? '' : v.split).trim().replace(/^\//, '');
      if (sp !== '') {
        const q = L.num(sp, 'Subnet prefix to split into', { integer: true, min: 0, max: 32 });
        if (q < prefix) L.fail(`Split into a prefix of ${prefix} or more (a /${q} is bigger than this /${prefix} network).`);
        const count = Math.pow(2, q - prefix), step = Math.pow(2, 32 - q);
        const shown = Math.min(count, 256);
        const rows = [];
        for (let k = 0; k < shown; k++) {
          const s = subnet(r.network + k * step, q);
          rows.push([k + 1, `${toIp(s.network)}/${q}`, `${toIp(s.first)} – ${toIp(s.last)}`, q >= 31 ? '—' : toIp(s.broadcast), L.fmt(s.usable, 0)]);
        }
        items.push({ label: `Subnets of /${q}`, value: `${L.fmt(count, 0)} subnets of ${L.fmt(Math.pow(2, 32 - q), 0)} addresses` });
        table = { caption: count > shown ? `First ${shown} of ${L.fmt(count, 0)} subnets` : `All /${q} subnets`, columns: ['#', 'Subnet', 'Host range', 'Broadcast', 'Hosts'], rows };
      }
      return { items, table, note: 'IPv4 only. Usable hosts leave out the network and broadcast addresses, except in /31 (two hosts, RFC 3021) and /32 (one host).' };
    }
  };
  return { meta, spec, parseIp, parsePrefix, subnet, toIp };
});
