(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'multiplication-table-generator', name: 'Multiplication Table Generator', tagline: 'Printable tables for any number',
    features: ['One number, a list (3, 7, 12) or a range (2-9)', 'Any start and end, like 1 to 10, 12 or 20', 'Decimals worked out exactly (1.5 × 3 = 4.5, never 4.499999)', 'Practice sheet with blanks instead of answers', 'Grid view and copy-ready text for printing'] };

  /** "7", "3, 7, 12", "2-9" or "2 to 9" -> list of numbers (whole or up to 3 decimals). */
  function parseNumbers(text) {
    const s = String(text === undefined || text === null ? '' : text).trim();
    if (!s) L.fail('Enter a number, like 7, or a range, like 2-9.');
    const out = [];
    // Mark ranges first ("2 - 9", "2 to 9" -> "2~9"), then split on commas and spaces.
    const marked = s.replace(/(\d)\s*(?:–|-|\bto\b)\s*(?=-?\d)/gi, '$1~');
    // "1,500" could be one number or the list 1 and 500: ask instead of guessing.
    const grouped = /(?:^|[\s;])-?\d{1,3}(?:,\d{3})+(?=$|[\s;~])/.exec(marked);
    if (grouped) L.fail(`"${grouped[0].trim()}" could be one number or a list. Write big numbers without commas (1500), and put a space after each comma in a list (1, 500).`);
    for (const tok of marked.split(/[\s,;]+/).filter(Boolean)) {
      const r = /^(-?\d+)~(-?\d+)$/.exec(tok);
      if (r) {
        const a = L.num(r[1], 'the start of the range', { min: -1000000, max: 1000000 }), b = L.num(r[2], 'the end of the range', { min: -1000000, max: 1000000 });
        if (b < a) L.fail(`The range "${tok.replace('~', '-')}" goes backwards. Write the smaller number first, like 2-9.`);
        if (b - a >= 20) L.fail('A range can have at most 20 numbers.');
        for (let x = a; x <= b; x++) out.push(x);
      } else {
        const n = L.num(tok, `"${tok.replace("~", "-")}"`, { min: -1000000, max: 1000000 });
        const dec = (tok.split('.')[1] || '').length;
        if (/e/i.test(tok) || dec > 3) L.fail(`Use at most 3 decimal places, like 2.125 (not "${tok}").`);
        out.push(n);
      }
      if (out.length > 20) L.fail('Make at most 20 tables at a time.');
    }
    return out;
  }

  function decimals(n) { const s = String(n); return s.indexOf('.') === -1 ? 0 : s.split('.')[1].length; }
  /** n × k without floating-point noise: works in whole thousandths. */
  function times(n, k) {
    const d = decimals(n), f = Math.pow(10, d);
    return Math.round(n * f) * k / f;
  }
  function show(x, d) { return L.fmtSmart(x, d); }

  const spec = {
    inputs: [
      { id: 'numbers', label: 'Table of (number, list or range)', type: 'text', value: '7', help: 'Examples: 7 · 3, 7, 12 · 2-9 · 1.5' },
      { id: 'from', label: 'Multiply from', type: 'number', value: '1' },
      { id: 'to', label: 'Multiply up to', type: 'number', value: '10' },
      { id: 'blanks', label: 'Practice sheet: leave the answers blank', type: 'checkbox', value: false }
    ],
    compute(v) {
      const nums = parseNumbers(v.numbers);
      const from = L.num(v.from, 'Multiply from', { integer: true, min: 0, max: 1000 });
      const to = L.num(v.to, 'Multiply up to', { integer: true, min: 0, max: 1000 });
      if (to < from) L.fail('"Multiply up to" must be at least "Multiply from".');
      if (to - from >= 100) L.fail('Show at most 100 rows (for example 1 to 100).');
      const blanks = v.blanks === true || v.blanks === 'true';
      const ks = []; for (let k = from; k <= to; k++) ks.push(k);
      const blocks = nums.map(n => {
        const d = decimals(n), lines = ks.map(k => `${show(n, d)} × ${k} = ${blanks ? '______' : show(times(n, k), d)}`);
        const w = Math.max.apply(null, lines.map(l => l.indexOf('=')));
        return `Table of ${show(n, d)}\n` + lines.map(l => ' '.repeat(w - l.indexOf('=')) + l).join('\n');
      });
      const last = nums[nums.length - 1];
      return {
        items: [
          { label: nums.length === 1 ? 'Table of' : 'Tables of', value: nums.map(n => show(n, decimals(n))).join(', ') },
          { label: 'Rows', value: `× ${from} to × ${to} (${ks.length} rows)` },
          { label: 'Last line', value: `${show(last, decimals(last))} × ${to} = ${blanks ? '______' : show(times(last, to), decimals(last))}` }
        ],
        text: blocks.join('\n\n'),
        table: { caption: 'Grid', columns: ['×'].concat(nums.map(n => show(n, decimals(n)))),
          rows: ks.map(k => [k].concat(nums.map(n => blanks ? '' : show(times(n, k), decimals(n))))) },
        note: 'Use Print or Copy text for a sheet to put on the wall or in a copy.'
      };
    }
  };
  return { meta, spec, parseNumbers, times };
});
