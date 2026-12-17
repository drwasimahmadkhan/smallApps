(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'grade-calculator-weighted', name: 'Grade Calculator (Weighted)', tagline: 'Final grade from weighted parts',
    features: ['Each part with marks obtained, total marks and weight (quizzes, mid-term, assignments, final)', 'Leave parts not yet graded blank to see your grade so far',
      'What you need on the remaining parts to reach a target', 'Letter grade on an HEC-style 4.0 scale or a simple A-F scale'] };

  // [minimum %, letter, grade points]. Example scales: universities publish their own, so check yours.
  const SCALES = {
    hec: { name: 'HEC-style scale (A from 85%)', bands: [[85, 'A', 4.0], [80, 'A-', 3.7], [75, 'B+', 3.3], [71, 'B', 3.0], [68, 'B-', 2.7], [64, 'C+', 2.3], [61, 'C', 2.0], [58, 'C-', 1.7], [54, 'D+', 1.3], [50, 'D', 1.0], [0, 'F', 0]] },
    simple: { name: 'Simple A-F scale (A from 90%)', bands: [[90, 'A', 4.0], [80, 'B', 3.0], [70, 'C', 2.0], [60, 'D', 1.0], [0, 'F', 0]] }
  };
  function letter(scaleId, pct) {
    const b = L.choice(SCALES, scaleId, 'grading scale').bands.find(x => pct + 1e-9 >= x[0]); // tolerance so 84.99999999 from floating point counts as 85
    return `${b[1]} (${L.fmt(b[2], 1)})`;
  }

  /** Weighted result. Parts with no score are still to come. */
  function grade(parts) {
    const done = parts.filter(p => p.score !== null);
    const earned = L.sum(done.map(p => p.score / p.max * p.weight));
    const gradedW = L.sum(done.map(p => p.weight)), restW = L.sum(parts.map(p => p.weight)) - gradedW;
    return { earned, gradedW, restW, soFar: gradedW ? earned / gradedW * 100 : NaN };
  }

  const spec = {
    inputs: [
      { id: 'parts', label: 'Parts of the course', type: 'rows', rowName: 'part', wide: true, columns: [
        { id: 'name', label: 'Part', placeholder: 'Mid-term' }, { id: 'score', label: 'Marks obtained (blank = not yet)', type: 'number' },
        { id: 'max', label: 'Total marks', type: 'number' }, { id: 'weight', label: 'Weight (%)', type: 'number' }],
        value: [{ name: 'Quizzes', score: '18', max: '20', weight: '10' }, { name: 'Mid-term', score: '32', max: '40', weight: '30' },
          { name: 'Assignments', score: '45', max: '50', weight: '20' }, { name: 'Final exam', score: '', max: '50', weight: '40' }] },
      { id: 'target', label: 'Target final grade (%)', type: 'number', value: '80' },
      { id: 'scale', label: 'Letter grades', type: 'select', value: 'hec', options: [{ value: 'hec', label: SCALES.hec.name }, { value: 'simple', label: SCALES.simple.name }] }
    ],
    compute(v) {
      const target = L.num(v.target, 'Target grade', { min: 0, max: 100 });
      L.choice(SCALES, v.scale, 'grading scale');
      const blank = x => String(x === undefined || x === null ? '' : x).trim() === '';
      const parts = [];
      (v.parts || []).forEach((r, i) => {
        const n = i + 1;
        if (blank(r.name) && blank(r.score) && blank(r.max) && blank(r.weight)) return;
        const name = String(r.name || '').trim() || `Part ${n}`;
        const max = L.num(r.max, `total marks for ${name}`, { positive: true, max: 100000 });
        const weight = L.num(r.weight, `the weight of ${name}`, { positive: true, max: 100 });
        const score = blank(r.score) ? null : L.num(r.score, `marks obtained for ${name}`, { min: 0 });
        if (score !== null && score > max) L.fail(`${name}: marks obtained (${score}) are more than the total marks (${max}).`);
        parts.push({ name, score, max, weight });
      });
      if (!parts.length) L.fail('Add at least one part with its total marks and weight.');
      const totalW = L.sum(parts.map(p => p.weight));
      if (Math.abs(totalW - 100) > 0.01) L.fail(`The weights add up to ${L.fmtSmart(totalW, 2)}%. They should add up to 100%.`);
      const g = grade(parts);
      if (!g.gradedW) L.fail('Enter the marks for at least one part.');
      const f1 = x => L.fmt(x, 1) + '%';
      const items = [];
      if (g.restW < 1e-9) {
        items.push({ label: 'Final grade', value: `${f1(g.earned)}: ${letter(v.scale, g.earned)}`, highlight: true });
        items.push({ label: `Target of ${L.fmtSmart(target, 2)}%`, value: g.earned >= target - 1e-9 ? 'reached' : `missed by ${L.fmt(target - g.earned, 1)} points` });
      } else {
        const need = (target - g.earned) / g.restW * 100;
        items.push({ label: 'Grade so far (graded parts only)', value: `${f1(g.soFar)}: ${letter(v.scale, g.soFar)}`, highlight: true });
        items.push({ label: `Needed on the remaining ${L.fmtSmart(g.restW, 2)}% for ${L.fmtSmart(target, 2)}%`,
          value: need <= 0 ? 'already secured, even with zero on the rest' : need > 100 ? `not reachable (would need ${f1(need)})` : `${f1(need)} average on what is left` });
        items.push({ label: 'Secured so far (out of 100)', value: L.fmt(g.earned, 2) + ' points' });
        items.push({ label: 'Highest possible final grade', value: f1(g.earned + g.restW) });
      }
      return {
        items,
        table: { caption: 'Breakdown', columns: ['Part', 'Marks', 'Score', 'Weight', 'Counts for'],
          rows: parts.map(p => [p.name, p.score === null ? `— / ${L.fmtSmart(p.max, 2)}` : `${L.fmtSmart(p.score, 2)} / ${L.fmtSmart(p.max, 2)}`,
            p.score === null ? 'not yet' : f1(p.score / p.max * 100), L.fmtSmart(p.weight, 2) + '%', p.score === null ? '—' : L.fmt(p.score / p.max * p.weight, 2)]) },
        note: `Letter grades use the ${SCALES[v.scale].name}, an example: your university's own cut-offs and rounding rules decide.`
      };
    }
  };
  return { meta, spec, grade, letter };
});
