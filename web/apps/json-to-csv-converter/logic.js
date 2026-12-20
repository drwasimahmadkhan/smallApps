(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'json-to-csv-converter', name: 'JSON to CSV Converter', tagline: 'Flatten JSON arrays into a downloadable CSV',
    features: ['Nested objects become dotted columns (address.city)', 'Columns from every row, not just the first', 'Arrays of values joined or kept as JSON', 'Opens in Excel with correct accents'] };
  /** Flatten nested objects into dotted keys. A dotted key that already exists gets " (2)", " (3)" so no value is lost. */
  function flatten(obj, prefix, out, arrays) {
    const put = (key, val) => { let k = key, n = 2; while (L.hasOwn(out, k)) k = `${key} (${n++})`; out[k] = val; };
    for (const [k, val] of Object.entries(obj)) {
      const key = prefix ? prefix + '.' + k : k;
      if (val !== null && typeof val === 'object' && !Array.isArray(val)) {
        if (Object.keys(val).length) flatten(val, key, out, arrays); else put(key, '');
      } else if (Array.isArray(val)) put(key, arrays === 'join' && val.every(x => x === null || typeof x !== 'object') ? val.join('; ') : JSON.stringify(val));
      else put(key, val);
    }
    return out;
  }
  /** First number literal (outside strings) that JSON.parse changes, such as a 19-digit ID, or ''. */
  function lossyNumber(text) {
    const s = String(text), num = /-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?/y;
    const norm = lit => {
      const [m, e] = lit.replace(/^-/, '').toLowerCase().split('e'), [ip, fp = ''] = m.split('.');
      const all = ip + fp, lead = all.length - all.replace(/^0+/, '').length, digits = all.slice(lead).replace(/0+$/, '');
      return digits ? (lit[0] === '-' ? '-' : '') + digits + 'e' + ((e ? Number(e) : 0) + ip.length - lead) : '0';
    };
    for (let i = 0; i < s.length; i++) {
      const c = s[i];
      if (c === '"') { i++; while (i < s.length && s[i] !== '"') { if (s[i] === '\\') i++; i++; } continue; }
      if (c !== '-' && (c < '0' || c > '9')) continue;
      num.lastIndex = i;
      const m = num.exec(s);
      if (!m) continue;
      const n = Number(m[0]);
      if (!Number.isFinite(n) || norm(m[0]) !== norm(String(n))) return m[0];
      i += m[0].length - 1;
    }
    return '';
  }
  function convert(text, opts) {
    const o = opts || {};
    if (!String(text || '').trim()) L.fail('Paste some JSON to convert.');
    let data;
    try { data = JSON.parse(text); } catch (e) { L.fail('This is not valid JSON: ' + e.message); }
    let from = '';
    if (!Array.isArray(data)) {
      const key = data && typeof data === 'object' ? Object.keys(data).find(k => Array.isArray(data[k])) : undefined;
      if (key !== undefined) { from = key; data = data[key]; } else data = [data];
    }
    if (!data.length) L.fail('The JSON array is empty.');
    const rows = data.map(r => (r !== null && typeof r === 'object' && !Array.isArray(r)) ? flatten(r, '', {}, o.arrays) : { value: Array.isArray(r) ? JSON.stringify(r) : r });
    const cols = [];
    const seen = new Set();
    for (const r of rows) for (const k of Object.keys(r)) if (!seen.has(k)) { seen.add(k); cols.push(k); }
    const cell = v => v === undefined || v === null ? '' : v;
    return { columns: cols, rows: rows.map(r => cols.map(c => cell(r[c]))), from };
  }
  /**
   * CSV text with any separator; quotes a cell holding the separator, a quote or a line break.
   * Text that a spreadsheet would run as a formula (=, +, -, @) gets a leading apostrophe; plain numbers are kept.
   */
  function toDelimited(columns, rows, sep) {
    const esc = x => { const s = L.csvSafeCell(x); return (s.includes(sep) || /["\n\r]/.test(s)) ? '"' + s.replace(/"/g, '""') + '"' : s; };
    return [columns, ...rows].map(r => r.map(esc).join(sep)).join('\n');
  }
  const spec = {
    inputs: [
      { id: 'json', label: 'JSON (an array of objects)', type: 'textarea', value: '[\n  {"name": "Ali", "city": "Lahore", "address": {"zip": "54000"}, "tags": ["a", "b"]},\n  {"name": "Sara", "city": "Karachi", "phone": "0300-0000000"}\n]' },
      { id: 'arrays', label: 'Lists inside rows', type: 'select', value: 'join', options: [{ value: 'join', label: 'Join with ;' }, { value: 'json', label: 'Keep as JSON text' }] },
      { id: 'delimiter', label: 'Separator', type: 'select', value: ',', options: [{ value: ',', label: 'Comma' }, { value: ';', label: 'Semicolon (Excel in many countries)' }, { value: 'tab', label: 'Tab' }] }
    ],
    compute(v) {
      const arrays = L.choice({ join: 'join', json: 'json' }, String(v.arrays || 'join'), 'way to write lists');
      const sep = L.choice({ ',': ',', ';': ';', tab: '\t' }, String(v.delimiter || ','), 'separator');
      const t = convert(v.json, { arrays });
      const lossy = lossyNumber(v.json);
      const items = [{ label: 'Rows', value: String(t.rows.length) }, { label: 'Columns', value: String(t.columns.length) }];
      if (t.from) items.push({ label: 'Rows taken from', value: `the "${t.from}" list` });
      return { items,
        text: '\ufeff' + toDelimited(t.columns, t.rows, sep), filename: sep === '\t' ? 'data.tsv' : 'data.csv',
        table: { caption: 'Preview', columns: t.columns, rows: t.rows, limit: 20 },
        note: lossy ? `Warning: the number ${lossy} is too long to keep exactly and changes in the CSV. Put long IDs in quotes in the JSON to keep every digit.` : '' };
    }
  };
  return { meta, spec, convert, flatten, toDelimited, lossyNumber };
});
