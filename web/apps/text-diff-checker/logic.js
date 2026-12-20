(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'text-diff-checker',
    name: 'Text Diff Checker',
    tagline: 'Compare two texts line by line with changes highlighted',
    features: ['Line-by-line comparison using the longest common subsequence (like diff)', 'Removed lines marked −, added lines marked +, with old and new line numbers',
      'Ignore case and ignore spacing options', 'Show every line or only the changes with context']
  };

  const MAX_CELLS = 4000000, MAX_LINES = 50000;

  function splitLines(text) {
    const s = String(text === undefined || text === null ? '' : text);
    if (s === '') return [];
    const out = s.split(/\r\n|\r|\n/);
    if (out[out.length - 1] === '') out.pop(); // a final newline does not make an extra line
    return out;
  }

  function keyFn(o) {
    return line => {
      let k = line;
      if (o.ignoreSpace) k = k.replace(/\s+/g, ' ').trim();
      if (o.ignoreCase) k = k.toLowerCase();
      return k;
    };
  }

  /** Line diff. Returns ops in order: {type: 'same'|'del'|'add', a, b, text} with 1-based line numbers. */
  function diff(aLines, bLines, o) {
    const key = keyFn(o || {});
    const A = aLines.map(key), B = bLines.map(key);
    let p = 0;
    while (p < A.length && p < B.length && A[p] === B[p]) p++;
    let s = 0;
    while (s < A.length - p && s < B.length - p && A[A.length - 1 - s] === B[B.length - 1 - s]) s++;
    const n = A.length - p - s, m = B.length - p - s;
    if ((n + 1) * (m + 1) > MAX_CELLS) L.fail(`Too many differing lines to compare (${n} × ${m}). Compare smaller parts of the texts.`);
    // lcs[i][j] = length of the LCS of A[p+i..] and B[p+j..] (middle part only)
    const W = m + 1;
    const lcs = new Uint32Array((n + 1) * W);
    for (let i = n - 1; i >= 0; i--) {
      for (let j = m - 1; j >= 0; j--) {
        lcs[i * W + j] = A[p + i] === B[p + j] ? lcs[(i + 1) * W + j + 1] + 1 : Math.max(lcs[(i + 1) * W + j], lcs[i * W + j + 1]);
      }
    }
    const ops = [];
    for (let k = 0; k < p; k++) ops.push({ type: 'same', a: k + 1, b: k + 1, text: aLines[k] });
    let i = 0, j = 0;
    while (i < n || j < m) {
      if (i < n && j < m && A[p + i] === B[p + j]) { ops.push({ type: 'same', a: p + i + 1, b: p + j + 1, text: aLines[p + i] }); i++; j++; }
      else if (j >= m || (i < n && lcs[(i + 1) * W + j] >= lcs[i * W + j + 1])) { ops.push({ type: 'del', a: p + i + 1, b: null, text: aLines[p + i] }); i++; }
      else { ops.push({ type: 'add', a: null, b: p + j + 1, text: bLines[p + j] }); j++; }
    }
    for (let k = 0; k < s; k++) ops.push({ type: 'same', a: aLines.length - s + k + 1, b: bLines.length - s + k + 1, text: aLines[aLines.length - s + k] });
    return ops;
  }

  /** Render ops; with context >= 0 only changed lines and that many neighbours are shown. */
  function render(ops, context) {
    const wa = String(Math.max(1, ...ops.map(o => o.a || 0))).length, wb = String(Math.max(1, ...ops.map(o => o.b || 0))).length;
    const line = o => `${o.type === 'del' ? '−' : o.type === 'add' ? '+' : ' '} ${String(o.a || '').padStart(wa)} ${String(o.b || '').padStart(wb)} │ ${o.text}`;
    if (context < 0) return ops.map(line).join('\n');
    const keep = ops.map(() => false);
    ops.forEach((o, k) => { if (o.type !== 'same') for (let d = -context; d <= context; d++) if (ops[k + d]) keep[k + d] = true; });
    const out = [];
    let gap = false;
    ops.forEach((o, k) => { if (keep[k]) { if (gap && out.length) out.push('  …'); out.push(line(o)); gap = false; } else gap = true; });
    return out.join('\n');
  }

  const spec = {
    inputs: [
      { id: 'a', label: 'Original text', type: 'textarea', value: 'Milk 2 litres\nEggs 12\nBread\nTea 500 g\nSugar 1 kg' },
      { id: 'b', label: 'Changed text', type: 'textarea', value: 'Milk 2 litres\nEggs 24\nBread\nSugar 1 kg\nRice 5 kg' },
      { id: 'ignoreCase', label: 'Ignore upper/lower case', type: 'checkbox', value: false },
      { id: 'ignoreSpace', label: 'Ignore differences in spacing', type: 'checkbox', value: false },
      { id: 'show', label: 'Show', type: 'select', value: 'all', options: [{ value: 'all', label: 'Every line' }, { value: '3', label: 'Only changes, with 3 lines around them' }, { value: '0', label: 'Only changes' }] }
    ],
    compute(v) {
      const a = splitLines(v.a), b = splitLines(v.b);
      if (!a.length && !b.length) L.fail('Paste some text in both boxes to compare.');
      if (a.length > MAX_LINES || b.length > MAX_LINES) L.fail(`Each text can have at most ${L.fmt(MAX_LINES, 0)} lines.`);
      if (!['all', '3', '0'].includes(String(v.show || 'all'))) L.fail('Choose what to show.');
      const ops = diff(a, b, v);
      const same = ops.filter(o => o.type === 'same').length, del = ops.filter(o => o.type === 'del').length, add = ops.filter(o => o.type === 'add').length;
      const sim = a.length + b.length ? 2 * same / (a.length + b.length) * 100 : 100;
      const changes = ops.filter(o => o.type !== 'same');
      return {
        items: [
          { label: 'Result', value: del + add === 0 ? 'The texts are the same' + (v.ignoreCase || v.ignoreSpace ? ' (with the options you chose)' : '') : `${del + add} line${del + add === 1 ? '' : 's'} differ`, highlight: true },
          { label: 'Lines removed (−)', value: String(del) },
          { label: 'Lines added (+)', value: String(add) },
          { label: 'Lines unchanged', value: String(same) },
          { label: 'Similarity', value: L.pct(sim, 1) },
          { label: 'Line counts', value: `${a.length} → ${b.length}` }
        ],
        text: render(ops, v.show === 'all' || v.show === undefined ? -1 : Number(v.show)),
        filename: 'diff.txt',
        table: changes.length ? { caption: 'Changed lines', columns: ['Change', 'Old line', 'New line', 'Text'], rows: changes.map(o => [o.type === 'del' ? 'Removed' : 'Added', o.a || '', o.b || '', o.text]), limit: 1000 } : undefined,
        note: 'Columns in the text view: change mark, old line number, new line number. A changed line shows as the old line removed and the new line added. Similarity = 2 × unchanged lines ÷ all lines.'
      };
    }
  };
  return { meta, spec, diff, render, splitLines };
});
