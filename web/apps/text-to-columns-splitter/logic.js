(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'text-to-columns-splitter', name: 'Text to Columns Splitter', tagline: 'Split text by a delimiter into a table',
    features: ['Comma, tab, semicolon, pipe, spaces or any text you choose as the separator', 'Keeps "quoted, text" together when you want it to',
      'Split only the first N times (like key: value lines)', 'Trim spaces, use the first line as headings', 'Copy or download as CSV or tab-separated text for Excel'] };

  const DELIMS = { comma: ',', tab: '\t', semicolon: ';', pipe: '|' };

  /** Split one line. `delim` is a string or 'space' (runs of whitespace). max = most splits (0 = no limit). */
  function splitLine(line, delim, o) {
    const out = [];
    let field = '', i = 0, inQ = false, quoted = false;
    const s = delim === 'space' ? line.trim() : line;
    const atDelim = k => {
      if (o.max && out.length >= o.max) return 0;
      if (delim === 'space') { const m = /^\s+/.exec(s.slice(k)); return m ? m[0].length : 0; }
      return s.startsWith(delim, k) ? delim.length : 0;
    };
    while (i < s.length) {
      const c = s[i];
      if (inQ) {
        if (c === '"') { if (s[i + 1] === '"') { field += '"'; i += 2; continue; } inQ = false; i++; continue; }
        field += c; i++; continue;
      }
      if (o.quotes && c === '"' && field.trim() === '' && !quoted) { inQ = true; quoted = true; field = ''; i++; continue; }
      const n = atDelim(i);
      if (n) { out.push(field); field = ''; quoted = false; i += n; continue; }
      field += c; i++;
    }
    if (inQ) return { cells: null };
    out.push(field);
    return { cells: o.trim ? out.map(x => x.trim()) : out };
  }

  function split(text, opts) {
    const o = opts || {};
    const src = String(text || '');
    if (!src.trim()) L.fail('Paste some text to split.');
    if (src.length > 5000000) L.fail('The text is too long (over 5,000,000 characters).');
    let delim;
    if (o.delimiter === 'custom') {
      delim = String(o.custom === undefined ? '' : o.custom).replace(/\\t/g, '\t');
      if (!delim) L.fail('Type the separator to split on (it can be more than one character, like " - ").');
      if (delim.length > 20) L.fail('Keep the separator under 20 characters.');
    } else if (o.delimiter === 'space') delim = 'space';
    else { delim = DELIMS[o.delimiter]; if (!delim) L.fail('Choose a separator.'); }
    let max = 0;
    const mRaw = String(o.max === undefined ? '' : o.max).trim();
    if (mRaw) {
      if (!/^\d+$/.test(mRaw)) L.fail('Enter "split at most" as a whole number, or leave it empty for no limit.');
      max = L.num(mRaw, 'Split at most', { integer: true, min: 1, max: 1000 });
    }
    const lines = L.lines(src);
    const rows = [];
    let blank = 0;
    lines.forEach((line, k) => {
      if (!line.trim()) { blank++; return; }
      const r = splitLine(line, delim, { quotes: !!o.quotes, trim: !!o.trim, max });
      if (!r.cells) L.fail(`Line ${k + 1} has a quote that is not closed. Close it, or untick "Keep quoted text together".`);
      rows.push(r.cells);
    });
    if (rows.length > 100000) L.fail('Split at most 100,000 lines at a time.');
    const width = rows.reduce((m, r) => Math.max(m, r.length), 0);
    if (width > 500) L.fail('That gives more than 500 columns; check the separator.');
    let header = null, body = rows;
    if (o.header) { header = rows[0]; body = rows.slice(1); }
    const columns = Array.from({ length: width }, (_, i) => (header && header[i] !== undefined && String(header[i]).trim()) || `Column ${i + 1}`);
    const short = body.filter(r => r.length < width).length;
    const padded = body.map(r => r.concat(Array(width - r.length).fill('')));
    return { columns, rows: padded, short, blank, delim };
  }

  function tsv(columns, rows) {
    const esc = v => { const s = String(v); return /[\t\n\r"]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s; };
    return [columns, ...rows].map(r => r.map(esc).join('\t')).join('\n');
  }

  const spec = {
    inputs: [
      { id: 'text', label: 'Text to split', type: 'textarea', rows: 8, value: 'Name, City, Phone, Amount\nAyesha Khan, Lahore, 0300-1234567, 2500\nBilal Ahmed, "Karachi, Sindh", 0321-7654321, 1800\nSara Malik, Islamabad, 0333-1112223, 3200', wide: true },
      { id: 'delimiter', label: 'Separator', type: 'select', value: 'comma', options: [{ value: 'comma', label: 'Comma ,' }, { value: 'tab', label: 'Tab' }, { value: 'semicolon', label: 'Semicolon ;' }, { value: 'pipe', label: 'Pipe |' }, { value: 'space', label: 'Spaces (one or more)' }, { value: 'custom', label: 'Other (type below)' }] },
      { id: 'custom', label: 'Other separator (\\t for tab)', type: 'text', value: '', placeholder: 'e.g.  -  or ::' },
      { id: 'max', label: 'Split at most (times per line, empty = no limit)', type: 'number', value: '' },
      { id: 'quotes', label: 'Keep "quoted, text" together', type: 'checkbox', value: true },
      { id: 'trim', label: 'Trim spaces around each piece', type: 'checkbox', value: true },
      { id: 'header', label: 'First line is the headings', type: 'checkbox', value: true },
      { id: 'format', label: 'Copy as', type: 'select', value: 'csv', options: [{ value: 'csv', label: 'CSV (comma separated)' }, { value: 'tsv', label: 'Tab separated (paste into Excel)' }] }
    ],
    compute(v) {
      if (!['csv', 'tsv'].includes(v.format)) L.fail('Choose CSV or tab separated.');
      const r = split(v.text, v);
      const items = [{ label: 'Rows', value: String(r.rows.length) }, { label: 'Columns', value: String(r.columns.length) },
        { label: 'Rows with fewer pieces', value: r.short ? `${r.short} (filled with blanks)` : 'none' }];
      if (r.blank) items.push({ label: 'Blank lines skipped', value: String(r.blank) });
      return {
        items,
        text: v.format === 'tsv' ? tsv(r.columns, r.rows) : L.toCSV(r.columns, r.rows), filename: v.format === 'tsv' ? 'columns.tsv' : 'columns.csv',
        table: { columns: r.columns, rows: r.rows }
      };
    }
  };
  return { meta, spec, split, splitLine, tsv };
});
