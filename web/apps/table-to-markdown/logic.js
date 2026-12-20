(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'table-to-markdown', name: 'Table to Markdown', tagline: 'Convert pasted spreadsheet rows to a Markdown table',
    features: ['Paste from Excel or Google Sheets (tabs), CSV, semicolon CSV, or terminal output lined up with spaces',
      'Also reads MySQL and psql result boxes (+----+ and ---+--- borders are dropped)', 'Number columns are right-aligned automatically',
      'Pipes in cells are escaped and short rows are padded'] };

  const DELIMS = { auto: 'Detect automatically', tab: 'Tab (Excel, Google Sheets)', comma: 'Comma (CSV)', semicolon: 'Semicolon', pipe: 'Pipe | (Markdown, psql, MySQL)', spaces: 'Two or more spaces (terminal output)' };

  /** Monospace width: wide East Asian characters and emoji take two columns, combining marks none. */
  function width(s) {
    let w = 0;
    for (const ch of String(s)) {
      if (/\p{M}|​|‍|️/u.test(ch)) continue;
      w += /[ᄀ-ᅟ⺀-꓏가-힣豈-﫿︰-﹏＀-｠￠-￦\u{1F300}-\u{1FAFF}\u{20000}-\u{3FFFD}]/u.test(ch) ? 2 : 1;
    }
    return w;
  }
  const BORDER = /^\s*[|+]?[\s\-=:+|]*[-=][\s\-=:+|]*[|+]?\s*$/; // +----+----+, |---|:--:|, ----+----
  function splitPipes(line) {
    let s = line.trim();
    if (s.startsWith('|')) s = s.slice(1);
    if (s.endsWith('|') && !s.endsWith('\\|')) s = s.slice(0, -1);
    const out = []; let cur = '';
    for (let i = 0; i < s.length; i++) {
      if (s[i] === '\\' && s[i + 1] === '|') { cur += '|'; i++; } else if (s[i] === '|') { out.push(cur.trim()); cur = ''; } else cur += s[i];
    }
    out.push(cur.trim());
    return out;
  }

  /** Picks the delimiter for `auto` from the non-empty lines. */
  function detect(lines) {
    if (lines.some(l => /^\s*\+[-=+]+\+?\s*$/.test(l)) || (lines.filter(l => l.includes('|')).length >= Math.ceil(lines.length / 2) && lines.some(l => BORDER.test(l)))) return 'pipe';
    if (lines.some(l => l.includes('\t'))) return 'tab';
    const per = ch => lines.map(l => l.split(ch).length - 1);
    const same = a => a[0] > 0 && a.every(x => x === a[0]);
    const commas = per(','), semis = per(';');
    if (same(semis) && semis[0] >= (commas[0] || 0)) return 'semicolon';
    if (commas.every(x => x > 0)) return 'comma';
    if (lines.filter(l => l.includes('|')).length === lines.length) return 'pipe';
    if (lines.length > 1 && lines.every(l => /\S\s{2,}\S/.test(l.trim()))) return 'spaces';
    return commas.some(x => x > 0) ? 'comma' : 'spaces';
  }

  function parse(text, delim) {
    // psql / MySQL footers like "(2 rows)" or "3 rows in set (0.00 sec)" are not data.
    const lines = L.lines(text).filter(l => l.trim() !== '' && !/^\s*\(\d+ rows?\)\s*$|^\s*\d+ rows? in set\b/i.test(l));
    if (!lines.length) L.fail('Paste some rows first.');
    const d = delim === 'auto' || !delim ? detect(lines) : delim;
    if (!Object.hasOwn(DELIMS, d) || d === 'auto') L.fail('Choose a delimiter.');
    let rows;
    const body = lines.join('\n');
    if (d === 'tab') rows = L.parseCSV(body, '\t');
    else if (d === 'comma') rows = L.parseCSV(body, ',');
    else if (d === 'semicolon') rows = L.parseCSV(body, ';');
    else if (d === 'pipe') rows = lines.filter(l => !BORDER.test(l)).map(splitPipes);
    else rows = lines.map(l => l.trim().split(/\s{2,}|\t/));
    rows = rows.map(r => r.map(c => String(c).trim())).filter(r => r.some(c => c !== ''));
    if (!rows.length) L.fail('No table rows found (only borders or blank lines).');
    return { rows, delim: d };
  }

  const NUM = /^[-+(]?(?:Rs\.?\s?|PKR\s?|\$|€|£)?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?%?\)?$|^[-+]?\.\d+%?$/i;
  function isNumber(s) { return NUM.test(String(s).trim()); }

  function toMarkdown(rows, header, alignNumbers) {
    const n = Math.max(...rows.map(r => r.length));
    if (n > 50) L.fail('Use at most 50 columns.');
    if (rows.length > 5000) L.fail('Use at most 5,000 rows.');
    const esc = c => String(c).replace(/\|/g, '\\|');
    let raw = rows.map(r => Array.from({ length: n }, (_, i) => r[i] === undefined ? '' : r[i]));
    if (!header) raw = [Array.from({ length: n }, (_, i) => 'Column ' + (i + 1))].concat(raw);
    const grid = raw.map(r => r.map(esc));
    const body = grid.slice(1);
    const right = Array.from({ length: n }, (_, i) => alignNumbers && body.some(r => r[i] !== '') && body.every(r => r[i] === '' || isNumber(r[i])));
    const w = Array.from({ length: n }, (_, i) => Math.max(3, ...grid.map(r => width(r[i]))));
    const pad = (s, i) => { const g = ' '.repeat(w[i] - width(s)); return right[i] ? g + s : s + g; };
    const line = r => '| ' + r.map(pad).join(' | ') + ' |';
    const sep = '| ' + w.map((x, i) => right[i] ? '-'.repeat(x - 1) + ':' : '-'.repeat(x)).join(' | ') + ' |';
    return { md: [line(grid[0]), sep].concat(body.map(line)).join('\n') + '\n', columns: n, bodyRows: body.length, right, grid: raw };
  }

  const spec = {
    inputs: [
      { id: 'text', label: 'Paste rows (from a spreadsheet, CSV or terminal)', type: 'textarea', rows: 8, wide: true,
        value: 'Item\tQty\tPrice (Rs)\nChai\t2\t240\nSamosa\t4\t200\nLassi\t1\t150' },
      { id: 'delim', label: 'Columns are separated by', type: 'select', value: 'auto', options: Object.keys(DELIMS).map(k => ({ value: k, label: DELIMS[k] })) },
      { id: 'header', label: 'First row is the header', type: 'checkbox', value: true },
      { id: 'nums', label: 'Right-align number columns', type: 'checkbox', value: true }
    ],
    compute(v) {
      const text = String(v.text || '');
      if (text.length > 1000000) L.fail('Paste at most 1,000,000 characters.');
      const p = parse(text, v.delim);
      const t = toMarkdown(p.rows, v.header !== false, v.nums !== false);
      return {
        items: [{ label: 'Columns', value: String(t.columns) }, { label: 'Rows (without header)', value: String(t.bodyRows) },
          { label: 'Read as', value: DELIMS[p.delim] }, { label: 'Right-aligned columns', value: String(t.right.filter(Boolean).length) }],
        text: t.md, filename: 'table.md',
        table: { caption: 'Preview', columns: t.grid[0].map((c, i) => c || 'Column ' + (i + 1)), rows: t.grid.slice(1), limit: 200 }
      };
    }
  };
  return { meta, spec, parse, detect, toMarkdown, isNumber };
});
