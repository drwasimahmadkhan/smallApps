(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'percentage-calculator', name: 'Percentage Calculator', tagline: 'X% of Y, percentage change and more',
    features: ['X% of Y', 'X is what % of Y', 'Percentage increase or decrease', 'Add or subtract a percentage'] };
  const MODES = {
    of: { a: 'Percentage (%)', b: 'Of value', f: (a, b) => a / 100 * b, d: (a, b) => `${L.fmtSmart(a)}% of ${L.fmtSmart(b)}` },
    what: { a: 'Value', b: 'Out of', f: (a, b) => { if (!b) L.fail('"Out of" cannot be zero.'); return a / b * 100; }, d: (a, b) => `${L.fmtSmart(a)} is this % of ${L.fmtSmart(b)}`, pct: true },
    change: { a: 'From', b: 'To', f: (a, b) => { if (!a) L.fail('"From" cannot be zero for a percentage change.'); return (b - a) / Math.abs(a) * 100; }, d: (a, b) => `Change from ${L.fmtSmart(a)} to ${L.fmtSmart(b)}`, pct: true },
    add: { a: 'Value', b: 'Add %', f: (a, b) => a * (1 + b / 100), d: (a, b) => `${L.fmtSmart(a)} + ${L.fmtSmart(b)}%` },
    sub: { a: 'Value', b: 'Subtract %', f: (a, b) => a * (1 - b / 100), d: (a, b) => `${L.fmtSmart(a)} − ${L.fmtSmart(b)}%` },
    reverse: { a: 'Final value', b: 'After adding %', f: (a, b) => { if (b <= -100) L.fail('Percentage must be above -100.'); return a / (1 + b / 100); }, d: (a, b) => `Original value before ${b < 0 ? '−' + L.fmtSmart(-b) : '+' + L.fmtSmart(b)}%` }
  };
  function calc(mode, a, b) { return L.choice(MODES, mode, 'calculation').f(a, b); }
  const LIMIT = 1e15; // keeps every result and difference finite and exact enough to show
  const spec = {
    inputs: [
      { id: 'mode', label: 'Calculation', type: 'select', value: 'of', options: [{ value: 'of', label: 'X% of Y' }, { value: 'what', label: 'X is what % of Y' }, { value: 'change', label: '% increase / decrease from X to Y' }, { value: 'add', label: 'Add X% to a value' }, { value: 'sub', label: 'Subtract X% from a value' }, { value: 'reverse', label: 'Original value before a % was added' }] },
      { id: 'a', label: 'First number', type: 'number', value: '15' },
      { id: 'b', label: 'Second number', type: 'number', value: '2,400' }
    ],
    compute(v) {
      const m = L.choice(MODES, v.mode, 'calculation');
      const a = L.num(v.a, m.a, { min: -LIMIT, max: LIMIT }), b = L.num(v.b, m.b, { min: -LIMIT, max: LIMIT });
      const r = calc(v.mode, a, b);
      if (!Number.isFinite(r)) L.fail('The numbers are too large to work with.');
      const items = [{ label: m.d(a, b), value: m.pct ? L.fmtSmart(r, 4) + '%' : L.fmtSmart(r, 4) }];
      const extra = {
        of: [['Remaining', L.fmtSmart(b - r, 4)], ['Formula', `${L.fmtSmart(a)} ÷ 100 × ${L.fmtSmart(b)}`]],
        what: [['Formula', `${L.fmtSmart(a)} ÷ ${L.fmtSmart(b)} × 100`]],
        change: [[b === a ? 'No change' : b > a ? 'Increase' : 'Decrease', L.fmtSmart(Math.abs(b - a), 4)], ['Formula', `(${L.fmtSmart(b)} − ${L.fmtSmart(a)}) ÷ |${L.fmtSmart(a)}| × 100`]],
        add: [['Amount added', L.fmtSmart(r - a, 4)], ['Formula', `${L.fmtSmart(a)} × (1 + ${L.fmtSmart(b)} ÷ 100)`]],
        sub: [['Amount taken off', L.fmtSmart(a - r, 4)], ['Formula', `${L.fmtSmart(a)} × (1 − ${L.fmtSmart(b)} ÷ 100)`]],
        reverse: [['Amount that was added', L.fmtSmart(a - r, 4)], ['Formula', `${L.fmtSmart(a)} ÷ (1 + ${L.fmtSmart(b)} ÷ 100)`]]
      }[v.mode];
      extra.forEach(([label, value]) => items.push({ label, value }));
      return { items };
    }
  };
  return { meta, spec, calc };
});
