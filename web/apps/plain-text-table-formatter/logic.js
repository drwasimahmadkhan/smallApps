(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'plain-text-table-formatter', name: 'Plain Text Table Formatter', tagline: 'Align columns in plain text',
    features: ['Paste rows split by tabs (from Excel), commas, pipes or two or more spaces', 'Plain aligned columns, ASCII grid, Unicode box lines or a Markdown table',
      'Numbers line up on the right, text on the left (or choose)', 'Chinese, Japanese and emoji counted as double width', 'Re-format a table you already have: old borders are removed'] };

  /** Columns a character takes in a monospace font: wide East Asian and emoji 2, combining marks 0. */
  function width(s) {
    let w = 0;
    for (const ch of String(s)) {
      if (/\p{M}|[​-‏︀-️]/u.test(ch)) continue;
      w += /[ᄀ-ᅟ⺀-꓏가-힣豈-﫿︰-﹏＀-｠￠-￦\u{1F300}-\u{1F64F}\u{1F900}-\u{1FAFF}\u{20000}-\u{3FFFD}]/u.test(ch) ? 2 : 1;
    }
    return w;
  }
  const isNum = s => /^[-+]?(?:Rs\.?\s?|\$|€|£)?(\d{1,3}(,\d{3})+|\d+)(\.\d+)?%?$/i.test(String(s).trim());
  const BORDER = /^\s*([+|│┃├┌└╞╘╒]?[\s\-=:+─━═┼┬┴┤┐┘╪╤╧╡╛╕|│]*)$/;

  const isBorder = l => BORDER.test(l) && /[-─=━═]/.test(l);
  function detect(all) {
    const lines = all.filter(l => !isBorder(l));
    if (lines.some(l => l.includes('\t'))) return 'tab';
    if (lines.length && lines.filter(l => /[|│]/.test(l)).length >= Math.ceil(lines.length / 2)) return 'pipe';
    if (lines.some(l => / {2,}\S/.test(l.trim()))) return 'spaces';
    if (lines.some(l => l.includes(','))) return 'comma';
    if (lines.some(l => l.includes(';'))) return 'semicolon';
    return 'spaces';
  }

  function parseRows(text, delim) {
    const src = String(text || '').replace(/\r\n?/g, '\n');
    let lines = src.split('\n').filter(l => l.trim());
    if (!lines.length) L.fail('Paste some rows to line up.');
    if (lines.length > 20000) L.fail('Format at most 20,000 rows at a time.');
    const d = delim === 'auto' ? detect(lines) : delim;
    let rows;
    if (d === 'comma' || d === 'semicolon') rows = L.parseCSV(lines.join('\n'), d === 'comma' ? ',' : ';');
    else if (d === 'pipe') {
      lines = lines.filter(l => !isBorder(l));
      rows = lines.map(l => {
        let s = l.trim().replace(/^[|│]/, '').replace(/(^|[^\\])[|│]$/, '$1');
        const out = []; let cur = '';
        for (let i = 0; i < s.length; i++) {
          if (s[i] === '\\' && s[i + 1] === '|') { cur += '|'; i++; continue; }
          if (s[i] === '|' || s[i] === '│') { out.push(cur); cur = ''; continue; }
          cur += s[i];
        }
        out.push(cur);
        return out;
      });
    } else if (d === 'tab') rows = lines.map(l => l.split('\t'));
    else if (d === 'spaces') rows = lines.map(l => l.trim().split(/\s{2,}/));
    else L.fail('Choose how the columns are separated.');
    rows = rows.map(r => r.map(c => c.trim())).filter(r => r.some(c => c));
    if (!rows.length) L.fail('No cells found; check the separator.');
    const n = rows.reduce((m, r) => Math.max(m, r.length), 0);
    if (n > 100) L.fail('That gives more than 100 columns; check the separator.');
    return { rows: rows.map(r => r.concat(Array(n - r.length).fill(''))), used: d };
  }

  function pad(s, w, align) {
    const gap = w - width(s);
    if (gap <= 0) return s;
    if (align === 'right') return ' '.repeat(gap) + s;
    if (align === 'center') return ' '.repeat(Math.floor(gap / 2)) + s + ' '.repeat(gap - Math.floor(gap / 2));
    return s + ' '.repeat(gap);
  }

  function format(rows, o) {
    const style = o.style || 'plain', header = !!o.header;
    if (!['plain', 'ascii', 'box', 'markdown'].includes(style)) L.fail('Choose a table style.');
    if (!['auto', 'left', 'right', 'center'].includes(o.align)) L.fail('Choose an alignment.');
    let gap = 2;
    const gRaw = String(o.gap === undefined || o.gap === '' ? '2' : o.gap).trim();
    if (!/^\d+$/.test(gRaw)) L.fail('Enter the space between columns as a whole number, like 2.');
    gap = L.num(gRaw, 'Space between columns', { integer: true, min: 1, max: 10 });
    const cellsOf = style === 'markdown' ? rows.map(r => r.map(c => c.replace(/\|/g, '\\|'))) : rows;
    const n = cellsOf[0].length;
    const body = header ? cellsOf.slice(1) : cellsOf;
    const aligns = Array.from({ length: n }, (_, c) => {
      if (o.align !== 'auto') return o.align;
      const vals = body.map(r => r[c]).filter(Boolean);
      return vals.length && vals.every(isNum) ? 'right' : 'left';
    });
    const widths = Array.from({ length: n }, (_, c) => Math.max(style === 'markdown' ? 3 : 1, ...cellsOf.map(r => width(r[c]))));
    const line = (r, l, m, rgt, sp) => l + r.map((c, i) => sp + pad(c, widths[i], aligns[i]) + sp).join(m) + rgt;
    const rule = (l, fill, m, rgt) => l + widths.map(w => fill.repeat(w + 2)).join(m) + rgt;
    const out = [];
    if (style === 'plain') {
      const g = ' '.repeat(gap);
      cellsOf.forEach((r, i) => {
        out.push(r.map((c, k) => pad(c, widths[k], aligns[k])).join(g).replace(/\s+$/, ''));
        if (header && i === 0) out.push(widths.map(w => '-'.repeat(w)).join(g));
      });
    } else if (style === 'ascii') {
      const sep = rule('+', '-', '+', '+');
      out.push(sep);
      cellsOf.forEach((r, i) => { out.push(line(r, '|', '|', '|', ' ')); if (header && i === 0) out.push(sep); });
      out.push(sep);
    } else if (style === 'box') {
      out.push(rule('┌', '─', '┬', '┐'));
      cellsOf.forEach((r, i) => { out.push(line(r, '│', '│', '│', ' ')); if (header && i === 0 && cellsOf.length > 1) out.push(rule('├', '─', '┼', '┤')); });
      out.push(rule('└', '─', '┴', '┘'));
    } else {
      const head = header ? cellsOf[0] : widths.map((_, i) => `Column ${i + 1}`);
      const rest = header ? cellsOf.slice(1) : cellsOf;
      head.forEach((h, i) => { widths[i] = Math.max(widths[i], width(h)); });
      out.push(line(head, '|', '|', '|', ' '));
      out.push('|' + widths.map((w, i) => ' ' + (aligns[i] === 'right' ? '-'.repeat(w - 1) + ':' : aligns[i] === 'center' ? ':' + '-'.repeat(w - 2) + ':' : '-'.repeat(w)) + ' ').join('|') + '|');
      rest.forEach(r => out.push(line(r, '|', '|', '|', ' ')));
    }
    return { text: out.join('\n'), widths, aligns };
  }

  const spec = {
    inputs: [
      { id: 'text', label: 'Rows (tabs from Excel, commas, pipes or 2+ spaces between columns)', type: 'textarea', rows: 8, value: 'Item\tQty\tPrice (Rs)\nTea (950g)\t2\t1,900\nSugar 1kg\t1\t160\nCooking oil 5L\t1\t2,850', wide: true },
      { id: 'delim', label: 'Columns are separated by', type: 'select', value: 'auto', options: [{ value: 'auto', label: 'Find out for me' }, { value: 'tab', label: 'Tabs' }, { value: 'comma', label: 'Commas' }, { value: 'semicolon', label: 'Semicolons' }, { value: 'pipe', label: 'Pipes |' }, { value: 'spaces', label: 'Two or more spaces' }] },
      { id: 'style', label: 'Style', type: 'select', value: 'plain', options: [{ value: 'plain', label: 'Plain columns' }, { value: 'ascii', label: 'ASCII grid +---+' }, { value: 'box', label: 'Box lines ┌─┐' }, { value: 'markdown', label: 'Markdown table' }] },
      { id: 'align', label: 'Alignment', type: 'select', value: 'auto', options: [{ value: 'auto', label: 'Numbers right, text left' }, { value: 'left', label: 'All left' }, { value: 'right', label: 'All right' }, { value: 'center', label: 'All centred' }] },
      { id: 'header', label: 'First row is the heading', type: 'checkbox', value: true },
      { id: 'gap', label: 'Spaces between columns (plain style)', type: 'number', value: '2' }
    ],
    compute(v) {
      const p = parseRows(v.text, v.delim || 'auto');
      const f = format(p.rows, v);
      const names = { tab: 'tabs', comma: 'commas', semicolon: 'semicolons', pipe: 'pipes', spaces: 'two or more spaces' };
      return {
        items: [{ label: 'Rows', value: String(p.rows.length) }, { label: 'Columns', value: String(p.rows[0].length) }, { label: 'Split on', value: names[p.used] + (v.delim === 'auto' ? ' (found automatically)' : '') },
          { label: 'Column alignment', value: f.aligns.join(', ') }, { label: 'Table width', value: f.text.split('\n').reduce((m, l) => Math.max(m, width(l)), 0) + ' characters' }],
        text: f.text, filename: 'table.txt',
        note: 'Use a monospace font (Courier, Consolas, a code block) to see the columns line up. Urdu and Arabic text can look out of line because it runs right to left.'
      };
    }
  };
  return { meta, spec, parseRows, format, width };
});
