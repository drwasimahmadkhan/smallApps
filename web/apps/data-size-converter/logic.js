(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'data-size-converter', name: 'Data Size Converter', tagline: 'Bits and bytes in decimal and binary', features: ['KB/MB/GB (1000) and KiB/MiB/GiB (1024)', 'Bits and bytes', 'Explains why a 1 TB drive shows 931 GB'] };
  const UNITS = [{ id: 'b', label: 'Bits', factor: 1 / 8 }, { id: 'B', label: 'Bytes', factor: 1 }];
  ['K', 'M', 'G', 'T', 'P'].forEach((p, i) => {
    UNITS.push({ id: p + 'B', label: p + 'B (decimal)', factor: Math.pow(1000, i + 1) });
    UNITS.push({ id: p + 'iB', label: p + 'iB (binary)', factor: Math.pow(1024, i + 1) });
  });
  UNITS.push({ id: 'Mb', label: 'Megabits', factor: 125000 }, { id: 'Gb', label: 'Gigabits', factor: 125000000 }, { id: 'kb', label: 'Kilobits', factor: 125 });
  const OPTIONS = UNITS.map(u => ({ value: u.id, label: u.label }));
  /** Seconds as a short readable duration. */
  function duration(sec) {
    if (sec < 1) return 'Under 1 second';
    if (sec > 3.15e9) return 'More than 100 years';
    const s = Math.round(sec), d = Math.floor(s / 86400), h = Math.floor(s % 86400 / 3600), m = Math.floor(s % 3600 / 60), r = s % 60;
    return [d && d + ' d', (d || h) && h + ' h', (d || h || m) && m + ' min', r + ' s'].filter(Boolean).join(' ');
  }
  const SUP = { '-': '⁻', 0: '⁰', 1: '¹', 2: '²', 3: '³', 4: '⁴', 5: '⁵', 6: '⁶', 7: '⁷', 8: '⁸', 9: '⁹' };
  /** Readable number: about 8 significant digits, powers of ten for very small or very large values. */
  function show(n) {
    if (!Number.isFinite(n)) return '—';
    const a = Math.abs(n);
    if (a === 0) return '0';
    if (a < 1e-6 || a >= 1e15) {
      const p = n.toExponential(5).split('e');
      return String(Number(p[0])) + ' × 10' + String(Number(p[1])).replace(/./g, c => SUP[c]);
    }
    return L.fmtSmart(n, Math.min(12, Math.max(0, 7 - Math.floor(Math.log10(a)))));
  }
  /** Converts x into every unit and picks the target unit; refuses unknown units and overflow. */
  function convertAll(units, x, from, to) {
    const rows = L.convertUnits(units, x, from);
    if (rows.some(r => !Number.isFinite(r.value))) L.fail('That number is too large to convert.');
    const target = rows.find(r => r.id === to);
    if (!target) L.fail('Choose a unit to convert to.');
    return { rows, target };
  }
  function result(c, from, extra, note) {
    const others = c.rows.filter(r => r.id !== from && r.id !== c.target.id).slice(0, 3);
    return {
      items: [{ label: c.target.label, value: show(c.target.value) }].concat(extra || [], others.map(r => ({ label: r.label, value: show(r.value) }))),
      table: { caption: 'All units', columns: ['Unit', 'Value'], rows: c.rows.map(r => [r.label, show(r.value)]) },
      note: note || ''
    };
  }
  const spec = {
    inputs: [
      { id: 'value', label: 'Value', type: 'number', value: '1' },
      { id: 'from', label: 'From', type: 'select', value: 'TB', options: OPTIONS },
      { id: 'to', label: 'To', type: 'select', value: 'GiB', options: OPTIONS },
      { id: 'mbps', label: 'Connection speed for download time (Mbps)', type: 'number', value: '100' }
    ],
    compute(v) {
      const x = L.num(v.value, 'Value', { min: 0 });
      const mbps = L.num(v.mbps === undefined || v.mbps === '' ? '100' : v.mbps, 'Connection speed', { positive: true, max: 1e7 });
      const c = convertAll(UNITS, x, v.from, v.to || 'GiB');
      const bits = c.rows.find(r => r.id === 'b').value;
      return result(c, v.from, [{ label: 'Download time at ' + L.fmtSmart(mbps, 2) + ' Mbps', value: duration(bits / (mbps * 1e6)) }],
        'Drive makers use decimal units (1 TB = 1,000,000,000,000 bytes); Windows shows binary units, so 1 TB appears as about 931 GiB. Internet speeds are in megabits (Mb), not megabytes (MB): 8 bits = 1 byte.');
    }
  };
  return { meta, spec, UNITS, show, duration };
});
