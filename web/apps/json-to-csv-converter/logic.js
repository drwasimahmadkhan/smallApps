(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'json-to-csv-converter', name: 'JSON to CSV Converter', tagline: 'Flatten JSON arrays into a downloadable CSV',
    features: ['Nested objects become dotted columns (address.city)', 'Columns from every row, not just the first', 'Arrays of values joined or kept as JSON', 'Opens in Excel with correct accents'] };
  function flatten(obj, prefix, out, arrays) {
    for (const [k, val] of Object.entries(obj)) {
      const key = prefix ? prefix + '.' + k : k;
      if (val !== null && typeof val === 'object' && !Array.isArray(val)) flatten(val, key, out, arrays);
      else if (Array.isArray(val)) out[key] = arrays === 'join' && val.every(x => x === null || typeof x !== 'object') ? val.join('; ') : JSON.stringify(val);
      else out[key] = val;
    }
    return out;
  }
  function convert(text, opts) {
    const o = opts || {};
    if (!String(text || '').trim()) L.fail('Paste some JSON to convert.');
    let data;
    try { data = JSON.parse(text); } catch (e) { L.fail('This is not valid JSON: ' + e.message); }
    if (!Array.isArray(data)) {
      const inner = data && typeof data === 'object' ? Object.values(data).find(Array.isArray) : null;
      data = inner || [data];
    }
    if (!data.length) L.fail('The JSON array is empty.');
    const rows = data.map(r => (r !== null && typeof r === 'object' && !Array.isArray(r)) ? flatten(r, '', {}, o.arrays) : { value: Array.isArray(r) ? JSON.stringify(r) : r });
    const cols = [];
    const seen = new Set();
    for (const r of rows) for (const k of Object.keys(r)) if (!seen.has(k)) { seen.add(k); cols.push(k); }
    const cell = v => v === undefined || v === null ? '' : v;
    return { columns: cols, rows: rows.map(r => cols.map(c => cell(r[c]))) };
  }
  /** CSV text with any separator; quotes a cell holding the separator, a quote or a line break. */
  function toDelimited(columns, rows, sep) {
    const esc = x => {
      let s = x === null || x === undefined ? '' : String(x);
      if (/^[=+\-@]/.test(s)) s = "'" + s;
      return (s.includes(sep) || /["\n\r]/.test(s)) ? '"' + s.replace(/"/g, '""') + '"' : s;
    };
    return [columns, ...rows].map(r => r.map(esc).join(sep)).join('\n');
  }
  const spec = {
    inputs: [
      { id: 'json', label: 'JSON (an array of objects)', type: 'textarea', value: '[\n  {"name": "Ali", "city": "Lahore", "address": {"zip": "54000"}, "tags": ["a", "b"]},\n  {"name": "Sara", "city": "Karachi", "phone": "0300-0000000"}\n]' },
      { id: 'arrays', label: 'Lists inside rows', type: 'select', value: 'join', options: [{ value: 'join', label: 'Join with ;' }, { value: 'json', label: 'Keep as JSON text' }] },
      { id: 'delimiter', label: 'Separator', type: 'select', value: ',', options: [{ value: ',', label: 'Comma' }, { value: ';', label: 'Semicolon (Excel in many countries)' }, { value: 'tab', label: 'Tab' }] }
    ],
    compute(v) {
      const t = convert(v.json, v);
      return { items: [{ label: 'Rows', value: String(t.rows.length) }, { label: 'Columns', value: String(t.columns.length) }],
        text: '﻿' + toDelimited(t.columns, t.rows, v.delimiter === 'tab' ? '\t' : v.delimiter === ';' ? ';' : ','), filename: v.delimiter === 'tab' ? 'data.tsv' : 'data.csv',
        table: { caption: 'Preview (first 20 rows)', columns: t.columns, rows: t.rows.slice(0, 20) } };
    }
  };
  return { meta, spec, convert, flatten, toDelimited };
});
