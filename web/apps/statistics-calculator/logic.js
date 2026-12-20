(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'statistics-calculator', name: 'Statistics Calculator', tagline: 'Mean, median, mode, variance and standard deviation',
    features: ['Paste numbers separated by spaces, commas or new lines', 'Sample (n - 1) or population (n) variance and standard deviation', 'All modes listed, or "no mode" when every value appears once', 'Count, sum, minimum, maximum and range'] };

  const TOKEN = /^[+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?$/i;
  function parseData(text) {
    const s = String(text === undefined || text === null ? '' : text).trim();
    if (!s) L.fail('Enter some numbers, separated by spaces, commas or new lines.');
    const parts = s.split(/[\s,;]+/).filter(Boolean);
    if (parts.length > 100000) L.fail('Use at most 100,000 numbers.');
    return parts.map((p, i) => {
      if (!TOKEN.test(p)) L.fail(`Value ${i + 1} ("${p.slice(0, 20)}") is not a number. Separate numbers with spaces, commas or new lines, and leave out thousands separators.`);
      const n = L.num(p, `value ${i + 1}`);
      if (Math.abs(n) > 1e12) L.fail(`Value ${i + 1} is too large (at most 1,000,000,000,000 either way).`);
      return n === 0 ? 0 : n;
    });
  }

  function stats(xs) {
    const n = xs.length;
    if (!n) L.fail('Enter at least one number.');
    const sorted = xs.slice().sort((a, b) => a - b);
    const sum = xs.reduce((a, b) => a + b, 0);
    const mean = sum / n;
    const ss = xs.reduce((a, x) => a + (x - mean) * (x - mean), 0); // two-pass: accurate for large values
    const median = n % 2 ? sorted[(n - 1) / 2] : (sorted[n / 2 - 1] + sorted[n / 2]) / 2;
    const freq = new Map();
    for (const x of sorted) freq.set(x, (freq.get(x) || 0) + 1);
    const top = Math.max.apply(null, [...freq.values()]);
    const modes = n === 1 ? [sorted[0]] : top === 1 ? [] : [...freq].filter(([, c]) => c === top).map(([x]) => x);
    return {
      n, sum, mean, median, modes, modeCount: top, min: sorted[0], max: sorted[n - 1], range: sorted[n - 1] - sorted[0],
      popVar: ss / n, sampleVar: n > 1 ? ss / (n - 1) : NaN
    };
  }

  const spec = {
    inputs: [
      { id: 'data', label: 'Numbers', type: 'textarea', rows: 5, value: '2, 4, 4, 4, 5, 5, 7, 9', wide: true, placeholder: '12 15 18 or one per line' },
      { id: 'kind', label: 'Your numbers are', type: 'select', value: 'sample', options: [{ value: 'sample', label: 'A sample (divide by n - 1)' }, { value: 'population', label: 'The whole population (divide by n)' }] },
      { id: 'decimals', label: 'Decimal places', type: 'number', value: '4' }
    ],
    compute(v) {
      const kind = String(v.kind || 'sample');
      if (kind !== 'sample' && kind !== 'population') L.fail('Choose sample or population.');
      const ds = String(v.decimals === undefined || v.decimals === null ? '' : v.decimals).trim();
      if (ds !== '' && !/^\d+$/.test(ds)) L.fail('Decimal places must be a whole number from 0 to 10.');
      const dp = ds === '' ? 4 : L.num(ds, 'Decimal places', { min: 0, max: 10, integer: true });
      const s = stats(parseData(v.data));
      const f = x => {
        if (!Number.isFinite(x)) return '—';
        const r = L.round(x, dp);
        if (r === 0 && x !== 0) return x.toExponential(3); // too small to show at this many decimals
        return L.fmtSmart(r === 0 ? 0 : r, dp);
      };
      const isSample = kind === 'sample';
      const variance = isSample ? s.sampleVar : s.popVar;
      const needTwo = isSample && s.n < 2 ? 'Needs at least 2 values for a sample' : null;
      const mode = !s.modes.length ? 'No mode (every value appears once)'
        : s.modes.slice(0, 10).map(f).join(', ') + (s.modes.length > 10 ? ` and ${s.modes.length - 10} more` : '') + (s.n > 1 ? ` (${s.modeCount} times${s.modes.length > 1 ? ' each' : ''})` : '');
      return {
        items: [
          { label: 'Mean (average)', value: f(s.mean) },
          { label: 'Median', value: f(s.median) },
          { label: 'Mode', value: mode },
          { label: `${isSample ? 'Sample' : 'Population'} variance`, value: needTwo || f(variance) },
          { label: `${isSample ? 'Sample' : 'Population'} standard deviation`, value: needTwo || f(Math.sqrt(variance)) },
          { label: 'Count', value: String(s.n) },
          { label: 'Range', value: `${f(s.range)} (from ${f(s.min)} to ${f(s.max)})` }
        ],
        table: { columns: ['Statistic', 'Value'], rows: [
          ['Count (n)', s.n], ['Sum', f(s.sum)], ['Minimum', f(s.min)], ['Maximum', f(s.max)], ['Mean', f(s.mean)], ['Median', f(s.median)],
          ['Sample variance (n - 1)', s.n > 1 ? f(s.sampleVar) : 'needs 2+ values'], ['Sample standard deviation', s.n > 1 ? f(Math.sqrt(s.sampleVar)) : 'needs 2+ values'],
          ['Population variance (n)', f(s.popVar)], ['Population standard deviation', f(Math.sqrt(s.popVar))]] },
        note: (/\d,\d{3}(?![\d.])/.test(String(v.data)) ? 'Check: something like 1,234 was read as two numbers, 1 and 234. If you meant one thousand two hundred and thirty-four, remove the comma. ' : '') +
          'Use "sample" when your numbers are a selection from a bigger group (most surveys and experiments), and "population" when you have every value.'
      };
    }
  };
  return { meta, spec, stats, parseData };
});
