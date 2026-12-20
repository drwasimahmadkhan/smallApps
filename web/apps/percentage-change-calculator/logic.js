(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'percentage-change-calculator', name: 'Percentage Change Calculator', tagline: 'Increase or decrease between values',
    features: ['Percentage increase or decrease from an old value to a new one', 'The change needed to get back (a 20% fall needs a 25% rise)', 'Average yearly (compound) change over several years', 'A whole series of values, like monthly prices, step by step'] };

  const MAX = 1e15;
  const sign = x => (x > 0 ? '+' : x < 0 ? '−' : '');
  // A change from a value very close to 0 can be astronomically large; say so instead of showing "Infinity".
  const huge = x => !Number.isFinite(x) || Math.abs(x) > MAX;
  const pctText = x => huge(x) ? 'Too large to show (the starting value is almost 0)' : sign(x) + L.fmt(Math.abs(x), 2) + '%';
  const numText = x => sign(x) + L.fmtSmart(Math.abs(x), 4);

  /** Percentage change from a to b, measured against |a|; null when a is 0. */
  function change(a, b) { return a === 0 ? null : (b - a) / Math.abs(a) * 100; }
  /** Average compound change per period from a to b over n periods; null unless both are above 0. */
  function perPeriod(a, b, n) { return a > 0 && b > 0 && n > 0 ? (Math.pow(b / a, 1 / n) - 1) * 100 : null; }

  /** Split "120 135 128" or one value per line into numbers. */
  function readSeries(text) {
    const parts = String(text === undefined || text === null ? '' : text).trim().split(/\s*[;\n]\s*|,\s+|\s+/).filter(Boolean);
    if (parts.length < 2) L.fail('Enter at least two values, one per line or separated by spaces.');
    if (parts.length > 500) L.fail('Enter at most 500 values.');
    return parts.map((p, i) => L.num(p, `value ${i + 1}`, { min: -MAX, max: MAX }));
  }

  function two(v) {
    const a = L.num(v.from, 'Old value', { min: -MAX, max: MAX }), b = L.num(v.to, 'New value', { min: -MAX, max: MAX });
    const n = L.num(v.periods, 'Number of years (or periods)', { positive: true, max: 1000 });
    const c = change(a, b), back = change(b, a), avg = perPeriod(a, b, n);
    const items = [
      { label: c === null ? 'Percentage change' : c > 0 ? 'Increase' : c < 0 ? 'Decrease' : 'No change', value: c === null ? 'Not defined: the old value is 0' : pctText(c), highlight: true },
      { label: 'Difference', value: numText(b - a) },
      { label: 'New value compared with old', value: a === 0 || huge(b / a * 100) ? '—' : `${L.fmtSmart(b / a, 4)} times (${L.fmt(b / a * 100, 2)}% of the old)` },
      { label: 'Change needed to get back', value: back === null ? 'Not defined: the new value is 0' : pctText(back) }
    ];
    if (a > 0 && b > 0) items.push({ label: 'Percentage difference (against the average)', value: L.fmt(Math.abs(b - a) / ((a + b) / 2) * 100, 2) + '%' });
    if (n !== 1) items.push({ label: `Average change per period (compound, over ${L.fmtSmart(n, 2)})`, value: avg === null ? 'Needs both values above 0' : pctText(avg) });
    const note = a < 0 || b < 0
      ? 'With a negative value the change is measured against the size of the old value, so read it with care (for example a loss getting smaller).'
      : 'Percentage change = (new − old) ÷ old × 100. Percentage difference compares the two against their average, for when neither is the "old" one.';
    return { items, note };
  }

  function series(v) {
    const xs = readSeries(v.series);
    const rows = xs.map((x, i) => {
      if (i === 0) return ['1', L.fmtSmart(x, 4), '—', '—'];
      const c = change(xs[i - 1], x);
      return [String(i + 1), L.fmtSmart(x, 4), numText(x - xs[i - 1]), c === null ? 'from 0' : pctText(c)];
    });
    const steps = xs.slice(1).map((x, i) => ({ i: i + 2, c: change(xs[i], x) })).filter(s => s.c !== null);
    const first = xs[0], last = xs[xs.length - 1], total = change(first, last), avg = perPeriod(first, last, xs.length - 1);
    const up = steps.length ? steps.reduce((m, s) => (s.c > m.c ? s : m)) : null, down = steps.length ? steps.reduce((m, s) => (s.c < m.c ? s : m)) : null;
    return {
      items: [
        { label: 'First to last', value: total === null ? 'Not defined: the first value is 0' : pctText(total), highlight: true },
        { label: 'Difference', value: numText(last - first) },
        { label: `Average change per step (compound, ${xs.length - 1} steps)`, value: avg === null ? 'Needs the first and last values above 0' : pctText(avg) },
        { label: 'Biggest rise', value: up && up.c > 0 ? `${pctText(up.c)} (to value ${up.i})` : 'None' },
        { label: 'Biggest fall', value: down && down.c < 0 ? `${pctText(down.c)} (to value ${down.i})` : 'None' }
      ],
      table: { caption: 'Step by step', columns: ['#', 'Value', 'Change', 'Change %'], rows },
      note: 'Each step is measured against the value before it. The average per step is the steady rate that would take the first value to the last.'
    };
  }

  const spec = {
    inputs: [
      { id: 'mode', label: 'Compare', type: 'select', value: 'two', options: [{ value: 'two', label: 'Two values (old and new)' }, { value: 'series', label: 'A series of values' }] },
      { id: 'from', label: 'Old value', type: 'number', value: '250' },
      { id: 'to', label: 'New value', type: 'number', value: '320' },
      { id: 'periods', label: 'Years (or periods) between them', type: 'number', value: '1', help: 'For an average yearly change, like a price that went from 100 to 200 in 5 years.' },
      { id: 'series', label: 'Series of values (for "a series")', type: 'textarea', rows: 5, value: '1200\n1350\n1280\n1500', placeholder: 'One value per line' }
    ],
    compute(v) {
      return L.choice({ two, series }, v.mode, 'comparison')(v);
    }
  };
  return { meta, spec, change, perPeriod, readSeries };
});
