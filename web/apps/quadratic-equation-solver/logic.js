(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'quadratic-equation-solver', name: 'Quadratic Equation Solver', tagline: 'Roots of ax²+bx+c with steps',
    features: ['Real and complex roots', 'Step-by-step working with the discriminant', 'Vertex and axis of symmetry', 'Falls back to a linear equation when a = 0'] };
  const f = n => L.fmtSmart(Math.abs(n) < 1e-12 ? 0 : n, 6);
  // A negative number inside working is bracketed, so (−3)² is not read as −3² = −9.
  const p = n => (n < 0 && f(n) !== '0' ? '(' + f(n) + ')' : f(n));
  function solve(a, b, c) {
    if (a === 0) {
      if (b === 0) return { kind: c === 0 ? 'all' : 'none', roots: [], steps: [c === 0 ? 'Every x is a solution (0 = 0).' : 'No solution (' + f(c) + ' = 0 is false).'] };
      return { kind: 'linear', roots: [-c / b], steps: ['a = 0, so this is linear: ' + f(b) + 'x ' + (c < 0 ? '− ' : '+ ') + f(Math.abs(c)) + ' = 0', 'x = −c / b = ' + f(-c / b)] };
    }
    const D = b * b - 4 * a * c;
    if (!Number.isFinite(D)) L.fail('The numbers are too large to work with; scale the equation down.');
    const steps = ['Discriminant D = b² − 4ac = ' + p(b) + '² − 4×' + p(a) + '×' + p(c) + ' = ' + f(D)];
    const vertex = { x: -b / (2 * a), y: c - b * b / (4 * a) };
    // Zero test relative to the size of b² and 4ac, so tiny coefficients (1e-6x² − 1e-14) still give two roots
    // while rounding noise such as 0.2² − 4×1×0.01 is still read as a repeated root.
    const scale = Math.max(b * b, Math.abs(4 * a * c));
    if (Math.abs(D) <= 1e-12 * scale) { steps.push('D = 0, so there is one repeated root: x = −b / 2a = ' + f(-b / (2 * a))); return { kind: 'double', roots: [-b / (2 * a)], D, vertex, steps }; }
    if (D > 0) {
      const s = Math.sqrt(D);
      // numerically stable form
      const q = -0.5 * (b + Math.sign(b || 1) * s);
      const r = [q / a, c / q].sort((x, y) => x - y);
      steps.push('D > 0, so two real roots: x = (−b ± √D) / 2a', 'x₁ = ' + f(r[0]) + ', x₂ = ' + f(r[1]));
      return { kind: 'real', roots: r, D, vertex, steps };
    }
    const re = -b / (2 * a), im = Math.sqrt(-D) / (2 * Math.abs(a));
    steps.push('D < 0, so two complex roots: x = (−b ± i√|D|) / 2a', 'x = ' + f(re) + ' ± ' + f(im) + 'i');
    return { kind: 'complex', roots: [], re, im, D, vertex, steps };
  }
  const spec = {
    inputs: [{ id: 'a', label: 'a (x² term)', type: 'number', value: '1' }, { id: 'b', label: 'b (x term)', type: 'number', value: '-3' }, { id: 'c', label: 'c (constant)', type: 'number', value: '2' }],
    compute(v) {
      const a = L.num(v.a, 'a'), b = L.num(v.b, 'b'), c = L.num(v.c, 'c');
      const r = solve(a, b, c);
      const items = r.kind === 'complex' ? [{ label: 'Roots', value: f(r.re) + ' ± ' + f(r.im) + 'i' }]
        : r.kind === 'none' ? [{ label: 'Roots', value: 'No solution' }] : r.kind === 'all' ? [{ label: 'Roots', value: 'Any x' }]
        : [{ label: r.roots.length > 1 ? 'Roots' : 'Root', value: r.roots.map(f).join(' and ') }];
      if (r.vertex) items.push({ label: 'Vertex', value: '(' + f(r.vertex.x) + ', ' + f(r.vertex.y) + ')' }, { label: 'Axis of symmetry', value: 'x = ' + f(r.vertex.x) },
        { label: 'Discriminant', value: f(r.D) }, { label: 'Opens', value: a > 0 ? 'upward (minimum at the vertex)' : 'downward (maximum at the vertex)' });
      return { items, text: r.steps.join('\n') };
    }
  };
  return { meta, spec, solve };
});
