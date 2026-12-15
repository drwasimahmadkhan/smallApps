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
    reverse: { a: 'Final value', b: 'After adding %', f: (a, b) => { if (b <= -100) L.fail('Percentage must be above -100.'); return a / (1 + b / 100); }, d: (a, b) => `Original value before +${L.fmtSmart(b)}%` }
  };
  function calc(mode, a, b) { const m = MODES[mode]; if (!m) L.fail('Choose a calculation.'); return m.f(a, b); }
  const spec = {
    inputs: [
      { id: 'mode', label: 'Calculation', type: 'select', value: 'of', options: [{ value: 'of', label: 'X% of Y' }, { value: 'what', label: 'X is what % of Y' }, { value: 'change', label: '% increase / decrease from X to Y' }, { value: 'add', label: 'Add X% to a value' }, { value: 'sub', label: 'Subtract X% from a value' }, { value: 'reverse', label: 'Original value before a % was added' }] },
      { id: 'a', label: 'First number', type: 'number', value: '15' },
      { id: 'b', label: 'Second number', type: 'number', value: '2,400' }
    ],
    compute(v) {
      const m = MODES[v.mode] || L.fail('Choose a calculation.');
      const a = L.num(v.a, m.a), b = L.num(v.b, m.b);
      const r = calc(v.mode, a, b);
      return { items: [{ label: m.d(a, b), value: m.pct ? L.fmtSmart(r, 4) + '%' : L.fmtSmart(r, 4) }] };
    }
  };
  return { meta, spec, calc };
});
