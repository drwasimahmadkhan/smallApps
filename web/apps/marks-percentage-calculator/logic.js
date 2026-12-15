(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'marks-percentage-calculator', name: 'Marks Percentage Calculator', tagline: 'Percentage and grade from obtained marks',
    features: ['Single total or subject-wise marks', 'Grade by common Pakistani board scale', 'Marks needed for a target percentage'] };
  const GRADES = [[90, 'A+'], [80, 'A'], [70, 'B'], [60, 'C'], [50, 'D'], [40, 'E'], [0, 'F']];
  function grade(p) { return GRADES.find(g => p >= g[0])[1]; }
  function calc(obtained, total, target) {
    if (obtained > total) L.fail('Obtained marks cannot be more than total marks.');
    const p = obtained / total * 100;
    return { pct: p, grade: grade(p), needForTarget: Math.max(0, Math.ceil(target / 100 * total - obtained - 1e-9)) };
  }
  const spec = {
    inputs: [
      { id: 'obtained', label: 'Marks obtained', type: 'number', value: '935' },
      { id: 'total', label: 'Total marks', type: 'number', value: '1100' },
      { id: 'target', label: 'Target percentage (optional)', type: 'number', value: '90' }
    ],
    compute(v) {
      const o = L.num(v.obtained, 'Marks obtained', { min: 0 });
      const t = L.num(v.total, 'Total marks', { positive: true });
      const target = L.num(v.target || '0', 'Target', { min: 0, max: 100 });
      const r = calc(o, t, target);
      const items = [{ label: 'Percentage', value: L.pct(r.pct) }, { label: 'Grade', value: r.grade }];
      if (target) items.push({ label: 'More marks needed for ' + target + '%', value: String(r.needForTarget) });
      return { items, note: 'Grades: A+ 90+, A 80+, B 70+, C 60+, D 50+, E 40+, below 40 F (common board scale).' };
    }
  };
  return { meta, spec, calc, grade };
});
