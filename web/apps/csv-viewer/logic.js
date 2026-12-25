(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'csv-viewer', name: 'CSV Viewer', tagline: 'Open a CSV as a sortable table in the browser',
    features: ['Paste CSV or open a .csv file; nothing is uploaded', 'Finds the separator itself: comma, semicolon, tab or pipe', 'Sort by any column: numbers as numbers, text A to Z, blanks last',
      'Filter rows by any text', 'Shows each column\'s type, totals for number columns, and rows with missing fields', 'Download the sorted, filtered table as CSV'] };

  const DELIMS = { comma: ',', semicolon: ';', tab: '\t', pipe: '|' };

  /**
   * The separator that appears the same number of times on each of the first lines (outside quotes);
   * failing that, the one used most on the first line. Ties go to tab, then semicolon, pipe, comma.
   */
  function detectDelimiter(text) {
    const lines = String(text).replace(/^\uFEFF/, '').split(/\r\n|\r|\n/).filter(l => l.trim()).slice(0, 10);
    const order = ['\t', ';', '|', ','];
    const count = (line, d) => { let q = false, n = 0; for (const ch of line) { if (ch === '"') q = !q; else if (!q && ch === d) n++; } return n; };
    const stats = order.map(d => { const c = lines.map(l => count(l, d)); return { d, first: c[0] || 0, steady: c[0] > 0 && c.every(x => x === c[0]) }; });
    const steady = stats.filter(s => s.steady);
    const pool = steady.length ? steady : stats;
    let best = pool[0];
    for (const s of pool) if (s.first > best.first) best = s;
    return best.first > 0 ? best.d : ',';
  }

  /** A plain decimal number, optionally with 1,234 thousands commas or a trailing %. Null when the cell is not one. */
  function cellNumber(s) {
    const t = String(s).trim().replace(/%$/, '');
    if (!/^[-+]?((\d{1,3}(,\d{3})+|\d+)(\.\d+)?|\.\d+)$/.test(t)) return null;
    return Number(t.replace(/,/g, ''));
  }
  const isDate = s => /^\d{4}-\d{2}-\d{2}([ T]\d{2}:\d{2}(:\d{2})?)?$/.test(String(s).trim());

  function columnType(rows, c) {
    const vals = rows.map(r => r[c]).filter(x => String(x).trim() !== '');
    if (!vals.length) return 'empty';
    if (vals.every(x => cellNumber(x) !== null)) return 'number';
    if (vals.every(isDate)) return 'date';
    return 'text';
  }

  function load(text, opts) {
    const o = opts || {};
    const src = String(text || '');
    if (!src.trim()) L.fail('Paste some CSV or open a .csv file.');
    if (src.length > 20000000) L.fail('The file is too big for the browser view (over 20 MB).');
    const delim = o.delimiter && o.delimiter !== 'auto' ? DELIMS[o.delimiter] : detectDelimiter(src);
    if (!delim) L.fail('Choose a separator.');
    let rows = L.parseCSV(src, delim).filter(r => !(r.length === 1 && r[0].trim() === ''));
    if (!rows.length) L.fail('The CSV has no rows.');
    if (rows.length > 200001) L.fail('The CSV has more than 200,000 rows; split it into smaller files.');
    const width = rows.reduce((m, r) => Math.max(m, r.length), 0);
    let header;
    if (o.header) { header = rows[0]; rows = rows.slice(1); } else header = [];
    const used = new Map();
    const columns = Array.from({ length: width }, (_, i) => {
      let name = String(header[i] === undefined ? '' : header[i]).trim() || `Column ${i + 1}`;
      const k = name.toLowerCase();
      if (used.has(k)) { used.set(k, used.get(k) + 1); name = `${name} (${used.get(k)})`; } else used.set(k, 1);
      return name;
    });
    // Expected field count: the header's, or the most common row length when there is no header.
    const freq = new Map(); rows.forEach(r => freq.set(r.length, (freq.get(r.length) || 0) + 1));
    const expected = o.header ? header.length : [...freq].sort((a, b) => b[1] - a[1] || b[0] - a[0])[0][0];
    const ragged = rows.filter(r => r.length !== expected).length;
    const data = rows.map(r => columns.map((_, i) => r[i] === undefined ? '' : r[i]));
    return { columns, rows: data, delim, ragged, types: columns.map((_, i) => columnType(data, i)) };
  }

  function findColumn(columns, key) {
    const k = String(key || '').trim();
    if (!k) return -1;
    let idx = columns.findIndex(c => c.toLowerCase() === k.toLowerCase());
    if (idx < 0 && /^\d+$/.test(k)) idx = +k - 1;
    if (idx < 0 || idx >= columns.length) L.fail(`There is no column "${k}". Columns are: ${columns.join(', ')} (or use a number from 1 to ${columns.length}).`);
    return idx;
  }

  /** Stable sort: numbers by value, dates and text in natural A-Z order, blank cells always last. */
  function sortRows(rows, col, type, desc) {
    const coll = new Intl.Collator(undefined, { numeric: true, sensitivity: 'base' });
    const cmp = (a, b) => type === 'number' ? cellNumber(a) - cellNumber(b) : coll.compare(String(a).trim(), String(b).trim());
    return rows.map((r, i) => [r, i]).sort((x, y) => {
      const a = x[0][col], b = y[0][col];
      const ea = String(a).trim() === '', eb = String(b).trim() === '';
      if (ea || eb) return ea === eb ? x[1] - y[1] : ea ? 1 : -1;
      const c = cmp(a, b);
      return (desc ? -c : c) || x[1] - y[1];
    }).map(p => p[0]);
  }

  const DELIM_NAME = { ',': 'comma', ';': 'semicolon', '\t': 'tab', '|': 'pipe' };
  const SAMPLE = 'Date,Item,Category,Amount (Rs)\n2026-12-01,Groceries,Home,"4,250"\n2026-12-03,Petrol,Transport,6000\n2026-12-05,Electricity bill,Bills,8920.50\n2026-12-08,Lunch,Food,850\n2026-12-10,Internet,Bills,2999\n2026-12-12,Rickshaw,Transport,';

  const spec = {
    inputs: [
      { id: 'csv', label: 'CSV text', type: 'textarea', rows: 8, value: SAMPLE, wide: true },
      { id: 'file', label: 'Or open a CSV file (used instead of the text above)', type: 'file', accept: '.csv,.tsv,.txt,text/csv' },
      { id: 'delimiter', label: 'Separator', type: 'select', value: 'auto', options: [{ value: 'auto', label: 'Find it for me' }, { value: 'comma', label: 'Comma ,' }, { value: 'semicolon', label: 'Semicolon ;' }, { value: 'tab', label: 'Tab' }, { value: 'pipe', label: 'Pipe |' }] },
      { id: 'header', label: 'First row has column names', type: 'checkbox', value: true },
      { id: 'sortBy', label: 'Sort by column (name or number, blank = file order)', type: 'text', value: 'Amount (Rs)' },
      { id: 'order', label: 'Order', type: 'select', value: 'desc', options: [{ value: 'asc', label: 'Smallest / A first' }, { value: 'desc', label: 'Largest / Z first' }] },
      { id: 'filter', label: 'Only rows containing (optional)', type: 'text', value: '' }
    ],
    compute(v) {
      const fromFile = String(v.file || '').trim() !== '';
      const t = load(fromFile ? v.file : v.csv, { delimiter: v.delimiter, header: !!v.header });
      let rows = t.rows;
      const needle = String(v.filter || '').trim().toLowerCase();
      if (needle) rows = rows.filter(r => r.some(c => String(c).toLowerCase().includes(needle)));
      const col = findColumn(t.columns, v.sortBy);
      if (col >= 0) rows = sortRows(rows, col, t.types[col], v.order === 'desc');
      const items = [{ label: 'Rows', value: needle ? `${rows.length} of ${t.rows.length} match "${v.filter.trim()}"` : String(t.rows.length) },
        { label: 'Columns', value: String(t.columns.length) },
        { label: 'Sorted by', value: col < 0 ? 'file order' : `${t.columns[col]} (${t.types[col] === 'number' ? 'numbers' : t.types[col] === 'date' ? 'dates' : 'text'}, ${v.order === 'desc' ? 'high to low' : 'low to high'}, blanks last)` },
        { label: 'Separator', value: DELIM_NAME[t.delim] + (v.delimiter === 'auto' ? ' (found automatically)' : '') + (fromFile ? ', from the file' : '') },
        { label: 'Column types', value: t.columns.map((c, i) => `${c}: ${t.types[i]}`).join(', ') }];
      t.columns.forEach((c, i) => {
        if (t.types[i] !== 'number') return;
        const nums = rows.map(r => cellNumber(r[i])).filter(x => x !== null);
        items.push({ label: `Total of ${c}${needle ? ' (shown rows)' : ''}`, value: `${L.fmtSmart(L.round(L.sum(nums), 6), 6)} across ${nums.length} rows` });
      });
      if (t.ragged) items.push({ label: 'Rows with missing or extra fields', value: `${t.ragged} (padded with blanks)` });
      return { items, table: { columns: t.columns, rows, limit: 1000 },
        note: 'Download CSV saves the table as shown here: sorted and filtered.' };
    }
  };
  return { meta, spec, load, detectDelimiter, cellNumber, sortRows, findColumn };
});
