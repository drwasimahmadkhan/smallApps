(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'regex-tester',
    name: 'Regex Tester',
    tagline: 'Test regular expressions with live highlighted matches and groups',
    features: ['Matches marked in your text as you type', 'Every match with its position, line and column', 'Numbered and named capture groups',
      'Flags i, m, s and u, plus a replace preview with $1 and $<name>']
  };

  const OPEN = '⟦', CLOSE = '⟧';
  const MAX_TEXT = 200000, MAX_LIST = 500;

  function build(pattern, f) {
    if (!pattern) L.fail('Type a regular expression to test.');
    if (pattern.length > 2000) L.fail('The pattern is too long (over 2,000 characters).');
    const flags = 'g' + (f.i ? 'i' : '') + (f.m ? 'm' : '') + (f.s ? 's' : '') + (f.u ? 'u' : '');
    try { return new RegExp(pattern, flags); } catch (e) { L.fail('That is not a valid regular expression: ' + e.message.replace(/^Invalid regular expression: /, '')); }
  }

  /** Line and column (both from 1) of an index in the text. */
  function lineCol(text, index) {
    let line = 1, last = -1;
    for (let k = text.indexOf('\n'); k !== -1 && k < index; k = text.indexOf('\n', k + 1)) { line++; last = k; }
    return { line, col: index - last };
  }

  function findAll(re, text) {
    const out = [];
    for (const m of text.matchAll(re)) {
      out.push({ index: m.index, text: m[0], groups: m.slice(1), named: m.groups ? { ...m.groups } : null });
      if (out.length > 100000) L.fail('Over 100,000 matches. Make the pattern more specific.');
    }
    return out;
  }

  /** Text with every non-empty match wrapped in ⟦ ⟧; empty matches shown as ⟦⟧. */
  function mark(text, matches) {
    let out = '', pos = 0;
    for (const m of matches) {
      out += text.slice(pos, m.index) + OPEN + m.text + CLOSE;
      pos = m.index + m.text.length;
    }
    return out + text.slice(pos);
  }

  const show = s => s === undefined ? '(not matched)' : JSON.stringify(s).slice(1, -1);

  const spec = {
    inputs: [
      { id: 'pattern', label: 'Regular expression (without slashes)', type: 'text', value: '(?<year>\\d{4})-(?<month>\\d{2})-(\\d{2})', wide: true },
      { id: 'i', label: 'i: ignore case', type: 'checkbox', value: false },
      { id: 'm', label: 'm: ^ and $ match at every line', type: 'checkbox', value: false },
      { id: 's', label: 's: dot matches new lines', type: 'checkbox', value: false },
      { id: 'u', label: 'u: Unicode', type: 'checkbox', value: false },
      { id: 'text', label: 'Test text', type: 'textarea', value: 'Invoice 2024-03-15 paid.\nNext due 2024-04-15; final 2025-01-31.' },
      { id: 'replace', label: 'Replace with (optional, $1 or $<name> for groups)', type: 'text', value: '$<month>/$3/$<year>', wide: true }
    ],
    compute(v) {
      const text = String(v.text === undefined || v.text === null ? '' : v.text);
      if (text.length > MAX_TEXT) L.fail('The test text is too long (over 200,000 characters).');
      const re = build(String(v.pattern || ''), v);
      const matches = findAll(re, text);
      const groupCount = matches.length ? matches[0].groups.length : (new RegExp('|' + re.source, re.flags.replace('g', ''))).exec('').length - 1;
      const names = matches.length && matches[0].named ? Object.keys(matches[0].named) : [];
      const items = [
        { label: 'Matches', value: matches.length ? String(matches.length) : 'No match', highlight: true },
        { label: 'Capture groups', value: String(groupCount) + (names.length ? ` (named: ${names.join(', ')})` : '') },
        { label: 'Flags', value: '/' + re.flags + (re.flags === 'g' ? ' (none besides global)' : '') }
      ];
      const replace = String(v.replace === undefined || v.replace === null ? '' : v.replace);
      let out = 'Matches marked with ' + OPEN + ' ' + CLOSE + ':\n\n' + mark(text, matches);
      if (replace !== '') {
        const replaced = text.replace(re, replace);
        items.push({ label: 'Characters after replace', value: `${text.length} → ${replaced.length}` });
        out += '\n\nAfter replace:\n\n' + replaced;
      }
      const rows = matches.slice(0, MAX_LIST).map((m, k) => {
        const lc = lineCol(text, m.index);
        const groups = m.groups.map((g, gi) => `$${gi + 1}=${show(g)}`);
        if (m.named) for (const [n, g] of Object.entries(m.named)) groups.push(`${n}=${show(g)}`);
        return [k + 1, m.index, `${lc.line}:${lc.col}`, m.text === '' ? '(empty match)' : show(m.text), groups.join('  ') || '—'];
      });
      return {
        items,
        text: out,
        table: matches.length ? { caption: matches.length > MAX_LIST ? `First ${MAX_LIST} matches` : 'Matches', columns: ['#', 'Index', 'Line:col', 'Match', 'Groups'], rows } : undefined,
        note: 'Uses JavaScript regular expressions (the same as browsers and Node.js). Tabs and new lines inside matches are shown as \\t and \\n. A pattern with heavy backtracking can freeze the page on long text.'
      };
    }
  };
  return { meta, spec, build, findAll, mark, lineCol };
});
