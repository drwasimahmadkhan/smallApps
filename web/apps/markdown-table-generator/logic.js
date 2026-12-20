(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'markdown-table-generator', name: 'Markdown Table Generator', tagline: 'Build Markdown tables with a grid editor',
    features: ['Type into a grid of up to 6 columns', 'Or paste from Excel / Google Sheets (tabs), CSV, or an existing Markdown table to tidy it', 'Left, centre or right alignment per column', 'Neatly padded columns, with wide characters and emoji counted as two', 'Pipes and line breaks inside cells escaped'] };
  const COLS = ['A', 'B', 'C', 'D', 'E', 'F'];

  /** Monospace display width: wide East Asian characters and emoji take two columns, combining marks none. */
  function width(s) {
    let w = 0;
    for (const ch of String(s)) {
      if (/\p{M}|\u200B|\u200D|\uFE0F/u.test(ch)) continue;
      w += /[ᄀ-ᅟ⺀-꓏가-힣豈-﫿︰-﹏＀-｠￠-￦\u{1F300}-\u{1FAFF}\u{20000}-\u{3FFFD}]/u.test(ch) ? 2 : 1;
    }
    return w;
  }
  function cellText(s) { return String(s === undefined || s === null ? '' : s).trim().replace(/\r?\n/g, '<br>').replace(/\|/g, '\\|'); }

  function splitMdRow(line) {
    let s = line.trim();
    if (s.startsWith('|')) s = s.slice(1);
    if (s.endsWith('|') && !s.endsWith('\\|')) s = s.slice(0, -1);
    const cells = []; let cur = '';
    for (let i = 0; i < s.length; i++) {
      if (s[i] === '\\' && s[i + 1] === '|') { cur += '|'; i++; } else if (s[i] === '|') { cells.push(cur.trim()); cur = ''; } else cur += s[i];
    }
    cells.push(cur.trim());
    return cells;
  }
  const SEP_CELL = /^\s*:?-{1,}:?\s*$/;

  /** Pasted text → { rows, align } from a Markdown table, tab-separated text, or CSV. */
  function parsePasted(text) {
    const lines = L.lines(text).filter(l => l.trim() !== '');
    if (lines.length >= 2 && lines[0].includes('|') && splitMdRow(lines[1]).every(c => SEP_CELL.test(c))) {
      const align = splitMdRow(lines[1]).map(c => { c = c.trim(); return c.startsWith(':') && c.endsWith(':') ? 'center' : c.endsWith(':') ? 'right' : c.startsWith(':') ? 'left' : ''; });
      return { rows: [splitMdRow(lines[0])].concat(lines.slice(2).map(splitMdRow)), align, header: true };
    }
    const count = ch => lines.reduce((n, l) => n + l.split(ch).length - 1, 0);
    const delim = lines.some(l => l.includes('\t')) ? '\t' : count(';') > count(',') ? ';' : ',';
    return { rows: L.parseCSV(String(text).replace(/\s+$/, ''), delim).filter(r => r.some(c => c.trim() !== '')), align: null };
  }

  function parseAlign(text, n) {
    const toks = String(text || '').split(/[\s,]+/).filter(Boolean);
    if (toks.length > n) L.fail(`You gave ${toks.length} alignments for ${n} columns.`);
    return toks.map((t, i) => {
      const k = t.toLowerCase();
      if (['l', 'left'].includes(k)) return 'left';
      if (['c', 'center', 'centre', 'middle'].includes(k)) return 'center';
      if (['r', 'right'].includes(k)) return 'right';
      if (['-', 'none', 'default'].includes(k)) return '';
      return L.fail(`Alignment ${i + 1}: "${t}" should be left, center or right (or l, c, r).`);
    });
  }

  function sepCell(a, w) {
    if (a === 'left') return ':' + '-'.repeat(w - 1);
    if (a === 'right') return '-'.repeat(w - 1) + ':';
    if (a === 'center') return ':' + '-'.repeat(w - 2) + ':';
    return '-'.repeat(w);
  }
  function pad(s, w, a) {
    const gap = w - width(s);
    if (a === 'right') return ' '.repeat(gap) + s;
    if (a === 'center') { const l = Math.floor(gap / 2); return ' '.repeat(l) + s + ' '.repeat(gap - l); }
    return s + ' '.repeat(gap);
  }

  /** rows: array of arrays (first row = header). Returns Markdown text. */
  function toMarkdown(rows, align, pretty) {
    const n = Math.max(...rows.map(r => r.length));
    const grid = rows.map(r => Array.from({ length: n }, (_, i) => cellText(r[i])));
    const al = Array.from({ length: n }, (_, i) => align[i] || '');
    if (!pretty) {
      const line = r => '| ' + r.join(' | ') + ' |';
      return [line(grid[0]), line(al.map(a => sepCell(a, a === 'center' ? 5 : 4))), ...grid.slice(1).map(line)].join('\n') + '\n';
    }
    const w = al.map((a, i) => Math.max(3, ...grid.map(r => width(r[i]))));
    const line = r => '| ' + r.map((c, i) => pad(c, w[i], al[i])).join(' | ') + ' |';
    return [line(grid[0]), '| ' + al.map((a, i) => sepCell(a, w[i])).join(' | ') + ' |', ...grid.slice(1).map(line)].join('\n') + '\n';
  }

  const spec = {
    inputs: [
      { id: 'grid', label: 'Grid (first row is the header)', type: 'rows', rowName: 'row', columns: COLS.map(c => ({ id: c, label: c })),
        value: [{ A: 'Item', B: 'Qty', C: 'Price (Rs)' }, { A: 'Chai', B: '2', C: '120' }, { A: 'Samosa', B: '4', C: '200' }] },
      { id: 'paste', label: 'Or paste a table (from Excel, CSV or Markdown) — used instead of the grid', type: 'textarea', rows: 4, value: '' },
      { id: 'align', label: 'Alignment per column (e.g. left, right, right or l r r)', type: 'text', value: 'left, right, right' },
      { id: 'header', label: 'First row is the header', type: 'checkbox', value: true },
      { id: 'pretty', label: 'Pad columns so the text lines up', type: 'checkbox', value: true }
    ],
    compute(v) {
      let rows, parsedAlign = null;
      if (String(v.paste || '').trim()) {
        if (String(v.paste).length > 500000) L.fail('The pasted table is too large (over 500,000 characters).');
        const p = parsePasted(v.paste);
        rows = p.rows; parsedAlign = p.align;
      } else {
        rows = (v.grid || []).map(r => COLS.map(c => String(r[c] === undefined ? '' : r[c])));
        // drop empty rows and the empty columns on the right
        rows = rows.filter(r => r.some(c => c.trim() !== ''));
        const used = Math.max(0, ...rows.map(r => { let k = r.length; while (k > 0 && !r[k - 1].trim()) k--; return k; }));
        rows = rows.map(r => r.slice(0, used));
      }
      if (!rows.length || !rows.some(r => r.some(c => String(c).trim()))) L.fail('Type something into the grid or paste a table.');
      const n = Math.max(...rows.map(r => r.length));
      if (n > 30) L.fail('Use at most 30 columns.');
      if (rows.length > 2000) L.fail('Use at most 2,000 rows.');
      let align = parseAlign(v.align, n);
      if (!String(v.align || '').trim() && parsedAlign) align = parsedAlign;
      const all = v.header === false ? [Array.from({ length: n }, (_, i) => 'Column ' + (i + 1))].concat(rows) : rows;
      const md = toMarkdown(all, align, v.pretty !== false);
      return {
        items: [{ label: 'Columns', value: String(n) }, { label: 'Rows (without header)', value: String(all.length - 1) }, { label: 'Characters', value: String(md.length) }],
        text: md, filename: 'table.md',
        table: { caption: 'Preview', columns: all[0].concat(Array(n - all[0].length).fill('')).map((c, i) => String(c).trim() || COLS[i] || 'Column ' + (i + 1)), rows: all.slice(1).map(r => Array.from({ length: n }, (_, i) => r[i] === undefined ? '' : r[i])) }
      };
    }
  };
  return { meta, spec, toMarkdown, parsePasted, parseAlign, width };
});
