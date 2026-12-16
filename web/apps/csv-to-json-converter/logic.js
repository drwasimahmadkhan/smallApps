(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'csv-to-json-converter', name: 'CSV to JSON Converter', tagline: 'Turn CSV with headers into JSON objects',
    features: ['Handles quoted fields and commas inside values', 'Comma, semicolon or tab separated', 'Optional number and true/false detection', 'Nested keys from dotted headers'] };
  function detect(text) {
    const first = L.lines(text).find(l => l.trim()) || '';
    const counts = { ',': (first.match(/,/g) || []).length, ';': (first.match(/;/g) || []).length, '\t': (first.match(/\t/g) || []).length };
    return Object.keys(counts).sort((a, b) => counts[b] - counts[a])[0];
  }
  function typed(s) {
    const t = s.trim();
    if (/^-?(0|[1-9]\d{0,14})(\.\d+)?$/.test(t)) return Number(t);
    if (/^(true|false)$/i.test(t)) return t.toLowerCase() === 'true';
    if (t === '') return null;
    return s;
  }
  function setPath(obj, path, val) {
    const keys = path.split('.');
    let o = obj;
    keys.slice(0, -1).forEach(k => { if (typeof o[k] !== 'object' || o[k] === null) o[k] = {}; o = o[k]; });
    o[keys[keys.length - 1]] = val;
  }
  function delimOf(text, o) { return o.delimiter && o.delimiter !== 'auto' ? (o.delimiter === 'tab' ? '\t' : o.delimiter) : detect(text); }
  /** Rows with more cells than the header (those cells are dropped). */
  function extraCells(text, opts) {
    const rows = L.parseCSV(text, delimOf(text, opts || {})).filter(r => r.some(c => String(c).trim() !== ''));
    return rows.slice(1).filter(r => r.length > rows[0].length).length;
  }
  function convert(text, opts) {
    const o = opts || {};
    const delim = o.delimiter && o.delimiter !== 'auto' ? (o.delimiter === 'tab' ? '\t' : o.delimiter) : detect(text);
    const rows = L.parseCSV(text, delim).filter(r => r.some(c => String(c).trim() !== ''));
    if (rows.length < 2) L.fail('Paste CSV with a header row and at least one data row.');
    if (!String(text || '').trim()) L.fail('Paste some CSV to convert.');
    const head = rows[0].map((h, i) => String(h).trim() || `column${i + 1}`);
    const dup = head.find((h, i) => head.indexOf(h) !== i);
    if (dup) L.fail(`The column name "${dup}" appears twice.`);
    return rows.slice(1).map(r => {
      const obj = {};
      head.forEach((h, i) => { const raw = r[i] === undefined ? '' : String(r[i]); const val = o.types ? typed(raw) : raw; if (o.nested) setPath(obj, h, val); else obj[h] = val; });
      return obj;
    });
  }
  const spec = {
    inputs: [
      { id: 'csv', label: 'CSV with a header row', type: 'textarea', value: 'name,age,city,active\nAli,34,Lahore,true\n"Khan, Sara",29,Karachi,false' },
      { id: 'delimiter', label: 'Separator', type: 'select', value: 'auto', options: [{ value: 'auto', label: 'Detect' }, { value: ',', label: 'Comma' }, { value: ';', label: 'Semicolon' }, { value: 'tab', label: 'Tab' }] },
      { id: 'types', label: 'Turn numbers and true/false into real values', type: 'checkbox', value: true },
      { id: 'nested', label: 'Make nested objects from headers like address.city', type: 'checkbox', value: false }
    ],
    compute(v) {
      const data = convert(v.csv, v);
      const extra = extraCells(v.csv, v);
      return { items: [{ label: 'Objects', value: String(data.length) }, { label: 'Fields per object', value: String(Object.keys(data[0]).length) }],
        text: JSON.stringify(data, null, 2), filename: 'data.json',
        note: extra ? `Warning: ${extra} row${extra === 1 ? ' has' : 's have'} more cells than the header; the extra cells were left out.` : '' };
    }
  };
  return { meta, spec, convert, detect, extraCells };
});
