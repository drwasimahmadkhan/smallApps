(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'byte-size-converter', name: 'Byte Size Converter', tagline: 'Convert between bytes, KB, MB, GB with binary or decimal',
    features: ['Paste a list of sizes like 1.5 GB, 700 MiB or 123456789 (bytes)', 'Choose whether KB/MB/GB mean 1000 (drive makers, macOS) or 1024 (Windows, RAM)',
      'Exact byte count plus decimal (GB) and binary (GiB) form of every line', 'Total of all lines and whether it fits a given capacity'] };

  const DEC = ['B', 'KB', 'MB', 'GB', 'TB', 'PB'];
  const BIN = ['B', 'KiB', 'MiB', 'GiB', 'TiB', 'PiB'];
  const MAX_BYTES = Number.MAX_SAFE_INTEGER; // about 9 PB: every byte count stays exact

  /** Multiplier (in bytes) for a unit word. `binaryKB` decides whether plain KB/MB/GB mean 1024-based. */
  function unitFactor(unit, binaryKB) {
    const u = unit.trim();
    if (u === '' || /^(b|bytes?)$/i.test(u)) return 1;
    let m = /^([kmgtp])i(?:b)?$/i.exec(u);
    if (m) return Math.pow(1024, 'kmgtp'.indexOf(m[1].toLowerCase()) + 1);
    m = /^([kmgtp])(?:b|bytes?)?$/i.exec(u);
    if (m) return Math.pow(binaryKB ? 1024 : 1000, 'kmgtp'.indexOf(m[1].toLowerCase()) + 1);
    m = /^(kilo|mega|giga|tera|peta)(?:bytes?)?$/i.exec(u);
    if (m) return Math.pow(binaryKB ? 1024 : 1000, ['kilo', 'mega', 'giga', 'tera', 'peta'].indexOf(m[1].toLowerCase()) + 1);
    m = /^(kibi|mebi|gibi|tebi|pebi)(?:bytes?)?$/i.exec(u);
    if (m) return Math.pow(1024, ['kibi', 'mebi', 'gibi', 'tebi', 'pebi'].indexOf(m[1].toLowerCase()) + 1);
    return null;
  }

  /** "1.5 GB" -> bytes (rounded to a whole byte). Lines may start with a label: "Video: 700 MB". */
  function parseSize(line, binaryKB, where) {
    let s = line.trim();
    const colon = s.lastIndexOf(':');
    const label = colon >= 0 ? s.slice(0, colon).trim() : '';
    if (colon >= 0) s = s.slice(colon + 1).trim();
    const m = /^((?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?|\.\d+)\s*([a-z]*)$/i.exec(s);
    if (!m) L.fail(`${where}: write a size like 1.5 GB, 700 MiB or 123456 (bytes).`);
    if (/^(?:[kmgtp]?bits?|[kmgtp]bit|[kmgtp]?bps)$/i.test(m[2])) L.fail(`${where}: "${m[2]}" is bits; this tool works in bytes (8 bits = 1 byte).`);
    const f = unitFactor(m[2], binaryKB);
    if (f === null) L.fail(`${where}: unknown unit "${m[2]}". Use B, KB, MB, GB, TB, PB or KiB, MiB, GiB, TiB, PiB.`);
    const x = L.num(m[1], where, { min: 0 });
    const bytes = x * f;
    if (bytes > MAX_BYTES) L.fail(`${where} is too large (over about 9 PB).`);
    return { label, text: s, bytes: Math.round(bytes), exact: Number.isInteger(bytes) };
  }

  /** Human form in one system; `fixed` forces a unit index. */
  function human(bytes, binary, fixed) {
    const base = binary ? 1024 : 1000, names = binary ? BIN : DEC;
    let i = fixed;
    if (i === undefined || i === null) { i = 0; while (i < names.length - 1 && bytes >= Math.pow(base, i + 1)) i++; }
    const v = bytes / Math.pow(base, i);
    if (v > 0 && v < 0.000001) return '< 0.000001 ' + names[i];
    return (i === 0 ? L.fmt(v, 0) : L.fmtSmart(v, v < 0.01 && v > 0 ? 6 : 2)) + ' ' + names[i];
  }

  const UNIT_OPTS = [{ value: 'auto', label: 'Best fit' }].concat(DEC.map((u, i) => ({ value: String(i), label: `${u} / ${BIN[i]}` })));
  const spec = {
    inputs: [
      { id: 'sizes', label: 'Sizes (one per line, optional "label:" in front)', type: 'textarea', rows: 6, wide: true,
        value: 'Movie: 1.4 GB\nPhotos: 850 MB\nBackup: 2 GiB\nNotes: 524288' },
      { id: 'kb', label: 'Plain KB / MB / GB mean', type: 'select', value: 'dec', options: [
        { value: 'dec', label: '1000-based (drive makers, macOS, networking)' }, { value: 'bin', label: '1024-based (Windows Explorer, RAM)' }] },
      { id: 'unit', label: 'Show results in', type: 'select', value: 'auto', options: UNIT_OPTS },
      { id: 'capacity', label: 'Capacity to check against (optional, e.g. 16 GB USB)', type: 'text', value: '16 GB' }
    ],
    compute(v) {
      const bin = v.kb === 'bin';
      const raw = String(v.sizes || '');
      if (raw.length > 200000) L.fail('Paste at most 200,000 characters.');
      const lines = L.lines(raw).map((l, i) => [l, i + 1]).filter(([l]) => l.trim() !== '');
      if (!lines.length) L.fail('Type at least one size, like 1.5 GB.');
      if (lines.length > 2000) L.fail('Use at most 2,000 lines.');
      const fixed = v.unit === 'auto' || v.unit === undefined ? null : Number(v.unit);
      if (fixed !== null && !(Number.isInteger(fixed) && fixed >= 0 && fixed < DEC.length)) L.fail('Choose a unit to show.');
      const rows = lines.map(([l, n]) => parseSize(l, bin, 'Line ' + n));
      const total = L.sum(rows.map(r => r.bytes));
      if (total > MAX_BYTES) L.fail('The total is too large (over about 9 PB).');
      const items = [
        { label: 'Total', value: L.fmt(total, 0) + ' bytes' },
        { label: 'Decimal (1000)', value: human(total, false, fixed) },
        { label: 'Binary (1024)', value: human(total, true, fixed) },
        { label: 'Lines', value: String(rows.length) }
      ];
      const cap = String(v.capacity || '').trim();
      if (cap) {
        const c = parseSize(cap, bin, 'Capacity').bytes;
        if (c <= 0) L.fail('Capacity must be more than 0.');
        const left = c - total;
        items.push({ label: 'Fits in ' + cap + '?', value: left >= 0 ? `Yes, ${human(left, bin)} spare (${L.fmt(total / c * 100, 1)}% used)` : `No, ${human(-left, bin)} too much` });
      }
      return {
        items,
        table: { columns: ['Label', 'Entered', 'Bytes', 'Decimal', 'Binary'],
          rows: rows.map(r => [r.label, r.text, (r.exact ? '' : '≈ ') + L.fmt(r.bytes, 0), human(r.bytes, false, fixed), human(r.bytes, true, fixed)]) },
        note: '1 KB = 1,000 bytes and 1 KiB = 1,024 bytes. Windows shows 1024-based sizes but labels them KB, MB, GB, which is why a 1 TB drive shows as 931 GB. Formatted drives also lose a little space to the file system.'
      };
    }
  };
  return { meta, spec, parseSize, human, unitFactor };
});
