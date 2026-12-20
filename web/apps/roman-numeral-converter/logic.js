(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'roman-numeral-converter', name: 'Roman Numeral Converter', tagline: 'Convert numbers to Roman numerals and back',
    features: ['Numbers 1 to 3,999 to Roman numerals, and Roman numerals to numbers', 'Several lines at once: years, chapters, clock faces', 'Breakdown such as MCMXCIV = M + CM + XC + IV', 'Spots non-standard numerals like IIII or IC and shows the standard form'] };

  const PAIRS = [['M', 1000], ['CM', 900], ['D', 500], ['CD', 400], ['C', 100], ['XC', 90], ['L', 50], ['XL', 40], ['X', 10], ['IX', 9], ['V', 5], ['IV', 4], ['I', 1]];
  const VAL = { I: 1, V: 5, X: 10, L: 50, C: 100, D: 500, M: 1000 };
  const STANDARD = /^M{0,3}(CM|CD|D?C{0,3})(XC|XL|L?X{0,3})(IX|IV|V?I{0,3})$/;

  function toRomanParts(n) {
    if (!Number.isInteger(n) || n < 1 || n > 3999) L.fail(`${n} cannot be written in standard Roman numerals: use a whole number from 1 to 3,999 (there is no zero).`);
    const parts = [];
    for (const [s, v] of PAIRS) while (n >= v) { parts.push([s, v]); n -= v; }
    return parts;
  }
  const toRoman = n => toRomanParts(n).map(p => p[0]).join('');

  function fromRoman(text) {
    const s = String(text).trim().toUpperCase();
    if (!s) L.fail('Enter a Roman numeral.');
    if (!/^[IVXLCDM]+$/.test(s)) L.fail(`"${String(text).trim().slice(0, 20)}" has letters that are not Roman numerals (only I, V, X, L, C, D and M).`);
    if (!STANDARD.test(s)) {
      // Read it the loose way only to suggest the standard form.
      let total = 0;
      for (let i = 0; i < s.length; i++) { const v = VAL[s[i]], next = VAL[s[i + 1]] || 0; total += v < next ? -v : v; }
      const hint = total >= 1 && total <= 3999 ? ` Read loosely it would be ${total}, which is written ${toRoman(total)}.` : '';
      L.fail(`${s} is not a standard Roman numeral.${hint}`);
    }
    return s.match(/CM|CD|XC|XL|IX|IV|[MDCLXVI]/g).reduce((a, p) => a + (VAL[p] || VAL[p[1]] - VAL[p[0]]), 0);
  }

  function convert(line, mode) {
    const t = line.trim();
    const looksNumber = /^[\d,]+$/.test(t);
    const m = mode === 'auto' ? (looksNumber ? 'toRoman' : 'toNumber') : mode;
    if (m === 'toRoman') {
      if (!/^\d{1,3}(,\d{3})*$|^\d+$/.test(t)) L.fail(`"${t.slice(0, 20)}" is not a whole number to convert to Roman numerals.`);
      const n = Number(t.replace(/,/g, ''));
      const parts = toRomanParts(n);
      return { input: t, output: parts.map(p => p[0]).join(''), breakdown: parts.map(p => `${p[0]} (${p[1]})`).join(' + ') };
    }
    const n = fromRoman(t);
    return { input: t.toUpperCase(), output: n.toLocaleString('en-US'), breakdown: toRomanParts(n).map(p => `${p[0]} (${p[1]})`).join(' + ') };
  }

  const MODES = { auto: 'Detect automatically', toRoman: 'Number to Roman', toNumber: 'Roman to number' };
  const spec = {
    inputs: [
      { id: 'values', label: 'Numbers or numerals (one per line)', type: 'textarea', rows: 4, value: '2026\nMCMXCIV\n49' },
      { id: 'mode', label: 'Convert', type: 'select', value: 'auto', options: Object.keys(MODES).map(k => ({ value: k, label: MODES[k] })) },
      { id: 'breakdown', label: 'Show how each one is built', type: 'checkbox', value: true }
    ],
    compute(v) {
      const mode = String(v.mode || 'auto');
      if (!Object.hasOwn(MODES, mode)) L.fail('Choose how to convert.');
      const lines = String(v.values || '').split(/\r?\n/).map(s => s.trim()).filter(Boolean);
      if (!lines.length) L.fail('Enter a number such as 2026 or a numeral such as MMXXVI.');
      if (lines.length > 500) L.fail('Convert at most 500 lines at a time.');
      const out = lines.map((l, i) => {
        try { return convert(l, mode); } catch (e) { if (e && e.name === 'InputError') L.fail(lines.length > 1 ? `Line ${i + 1}: ${e.message}` : e.message); throw e; }
      });
      const cols = ['Input', 'Result'].concat(v.breakdown ? ['Breakdown'] : []);
      return {
        items: [
          { label: out[0].input, value: out[0].output },
          { label: 'Lines converted', value: String(out.length) },
          { label: 'Largest standard numeral', value: 'MMMCMXCIX = 3,999' }
        ],
        table: { columns: cols, rows: out.map(o => [o.input, o.output].concat(v.breakdown ? [o.breakdown] : [])) },
        note: 'Standard Roman numerals use I, V, X, L, C, D and M with subtractive pairs (IV, IX, XL, XC, CD, CM). Clock faces sometimes show IIII for 4; that is a design tradition, not the standard form.'
      };
    }
  };
  return { meta, spec, toRoman, fromRoman };
});
