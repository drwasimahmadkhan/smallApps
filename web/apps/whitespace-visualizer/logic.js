(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'whitespace-visualizer',
    name: 'Whitespace Visualizer',
    tagline: 'Show tabs, spaces and line endings',
    features: ['Marks spaces ·, tabs →, no-break spaces ⍽, other odd spaces ␣ and line endings ␊ (LF), ␍␊ (CRLF), ␍ (CR)',
      'Says whether a file uses Unix (LF), Windows (CRLF), old Mac (CR) or mixed line endings',
      'Finds trailing spaces, tab vs space indentation and lines that mix both', 'Indent width in columns at your tab size, line by line']
  };
  const MAX = 2000000;
  // L.num also reads 0x/0b/0o forms; only plain decimal numbers are accepted here.
  function num(value, label, opts) {
    const s = String(value === undefined || value === null ? '' : value).trim().replace(/,/g, '');
    if (s !== '' && !/^[+-]?(\d+\.?\d*|\.\d+)(e[+-]?\d+)?$/i.test(s)) L.fail(`Enter a valid number for ${label}.`);
    return L.num(value, label, opts);
  }
  // Unicode spaces other than the plain space, tab and no-break space.
  const ODD = new Set([0x1680, 0x2000, 0x2001, 0x2002, 0x2003, 0x2004, 0x2005, 0x2006, 0x2007, 0x2008, 0x2009, 0x200A, 0x202F, 0x205F, 0x3000]);
  const isOdd = ch => ODD.has(ch.codePointAt(0));
  const isWs = ch => ch === ' ' || ch === '\t' || ch === ' ' || isOdd(ch);

  /** Split into lines, remembering each line's own ending: 'LF', 'CRLF', 'CR' or '' for the last line. */
  function splitLines(text) {
    const out = [];
    const re = /\r\n|\n|\r/g;
    let last = 0, m;
    while ((m = re.exec(text))) {
      out.push({ text: text.slice(last, m.index), eol: m[0] === '\r\n' ? 'CRLF' : m[0] === '\n' ? 'LF' : 'CR' });
      last = m.index + m[0].length;
    }
    out.push({ text: text.slice(last), eol: '' });
    if (out.length > 1 && out[out.length - 1].text === '') out.pop(); // file ends with a line break
    return out;
  }

  function mark(ch) {
    if (ch === ' ') return '·';
    if (ch === '\t') return '→';
    if (ch === ' ') return '⍽';
    if (isOdd(ch)) return '␣';
    return ch;
  }
  const EOL_MARK = { LF: '␊', CRLF: '␍␊', CR: '␍', '': '' };

  /** Columns taken by leading whitespace with tab stops every `tab` columns. */
  function indentColumns(lead, tab) {
    let col = 0;
    for (const ch of lead) col = ch === '\t' ? (Math.floor(col / tab) + 1) * tab : col + 1;
    return col;
  }

  function analyse(text, tab) {
    const lines = splitLines(String(text));
    const c = { spaces: 0, tabs: 0, nbsp: 0, odd: 0, LF: 0, CRLF: 0, CR: 0, trailing: 0, tabIndent: 0, spaceIndent: 0, mixedIndent: 0, blankWs: 0 };
    const rows = [];
    const marked = lines.map((ln, i) => {
      for (const ch of ln.text) {
        if (ch === ' ') c.spaces++; else if (ch === '\t') c.tabs++; else if (ch === ' ') c.nbsp++; else if (isOdd(ch)) c.odd++;
      }
      if (ln.eol) c[ln.eol]++;
      const chars = Array.from(ln.text);
      let a = 0; while (a < chars.length && isWs(chars[a])) a++;
      let b = chars.length; while (b > a && isWs(chars[b - 1])) b--;
      const lead = chars.slice(0, a).join(''), trail = a === chars.length ? '' : chars.slice(b).join('');
      const blank = a === chars.length;
      const hasTab = lead.includes('\t'), hasSpace = /[^\t]/.test(lead);
      if (blank && chars.length) c.blankWs++;
      if (!blank && trail) c.trailing++;
      if (!blank && hasTab && hasSpace) c.mixedIndent++;
      else if (!blank && hasTab) c.tabIndent++;
      else if (!blank && hasSpace) c.spaceIndent++;
      const odd = chars.filter(ch => ch === ' ' || isOdd(ch)).length;
      const notes = [];
      if (blank && chars.length) notes.push('only whitespace');
      if (!blank && trail) notes.push(`${Array.from(trail).length} trailing`);
      if (!blank && hasTab && hasSpace) notes.push('tabs and spaces mixed');
      if (odd) notes.push(`${odd} no-break or odd space${odd === 1 ? '' : 's'}`);
      if (lead || notes.length) {
        const tabs = Array.from(lead).filter(ch => ch === '\t').length, other = Array.from(lead).length - tabs;
        const desc = blank ? '—' : !lead ? 'none' : [tabs ? `${tabs} tab${tabs === 1 ? '' : 's'}` : '', other ? `${other} space${other === 1 ? '' : 's'}` : ''].filter(Boolean).join(' + ') + ` = ${indentColumns(lead, tab)} columns`;
        rows.push([i + 1, desc, notes.join(', ') || 'ok', ln.eol || 'none (last line)']);
      }
      return Array.from(ln.text, mark).join('') + EOL_MARK[ln.eol];
    });
    const kinds = ['LF', 'CRLF', 'CR'].filter(k => c[k]);
    const style = !kinds.length ? 'No line breaks' : kinds.length > 1 ? 'Mixed (' + kinds.map(k => `${c[k]} ${k}`).join(', ') + ')'
      : { LF: 'LF (Unix, Linux, macOS)', CRLF: 'CRLF (Windows)', CR: 'CR (old Mac)' }[kinds[0]];
    const endsWithBreak = /(\r\n|\n|\r)$/.test(String(text));
    return { counts: c, style, rows, marked: marked.join('\n'), lines: lines.length, endsWithBreak };
  }

  const spec = {
    inputs: [
      { id: 'source', label: 'Check', type: 'select', value: 'text', options: [{ value: 'text', label: 'Text in the box' }, { value: 'file', label: 'Opened file (keeps its real line endings)' }] },
      { id: 'text', label: 'Text', type: 'textarea', value: 'def total(items):\n\treturn sum(items)  \n    # four spaces\n \tmixed indent', wide: true },
      { id: 'file', label: 'Or open a text file', type: 'file', accept: '.txt,.csv,.md,.py,.js,.json,.html,.css,.xml,.yml,.yaml,.ini,.log,text/*' },
      { id: 'tab', label: 'Tab width (columns)', type: 'number', value: '4' }
    ],
    compute(v) {
      const fromFile = v.source === 'file';
      if (v.source !== 'text' && !fromFile) L.fail('Choose what to check.');
      const text = String((fromFile ? v.file : v.text) || '');
      if (!text) L.fail(fromFile ? 'Open a text file first.' : 'Type or paste some text to check.');
      if (text.length > MAX) L.fail('The text is too long (over 2 million characters).');
      const tab = num(v.tab, 'Tab width', { integer: true, min: 1, max: 16 });
      const r = analyse(text, tab), c = r.counts;
      const note = (fromFile ? '' : 'Browsers turn every line break typed or pasted into a text box into LF, so to check Windows (CRLF) line endings open the file instead. ')
        + 'Key: · space, → tab, ⍽ no-break space, ␣ other unusual space, ␊ LF, ␍␊ CRLF, ␍ CR.';
      return {
        items: [
          { label: 'Line endings', value: r.style },
          { label: 'Spaces', value: L.fmtSmart(c.spaces) },
          { label: 'Tabs', value: L.fmtSmart(c.tabs) },
          { label: 'No-break spaces', value: L.fmtSmart(c.nbsp) },
          { label: 'Other unusual spaces', value: L.fmtSmart(c.odd) },
          { label: 'Lines with trailing whitespace', value: L.fmtSmart(c.trailing) },
          { label: 'Indented with tabs / spaces / both', value: `${c.tabIndent} / ${c.spaceIndent} / ${c.mixedIndent}` },
          { label: 'Lines that are only whitespace', value: L.fmtSmart(c.blankWs) },
          { label: 'Lines', value: L.fmtSmart(r.lines) + (r.endsWithBreak ? ' (ends with a line break)' : ' (no line break at the end)') }
        ],
        text: r.marked, filename: 'whitespace-marked.txt',
        table: { caption: 'Lines with indentation or whitespace to notice', columns: ['Line', 'Indent', 'Whitespace', 'Ending'], rows: r.rows, limit: 1000 },
        note
      };
    }
  };
  return { meta, spec, analyse, splitLines, indentColumns };
});
