(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'marks-percentage-calculator', name: 'Marks Percentage Calculator', tagline: 'Percentage and grade from obtained marks',
    features: ['Single total or subject-wise marks', 'Grade by the classic Pakistani board (BISE) scale: A+ from 80%, pass at 33%, or a simple 10-point scale',
      'Flags subjects below the pass mark, since boards need a pass in every subject', 'Marks needed for a target percentage'] };
  const SCALES = {
    bise: { label: 'Classic board (BISE) scale: A+ 80%+, A 70%+, B 60%+, C 50%+, D 40%+, E 33%+, F below 33%', pass: 33,
      grades: [[80, 'A+'], [70, 'A'], [60, 'B'], [50, 'C'], [40, 'D'], [33, 'E'], [0, 'F']] },
    ten: { label: 'Simple 10-point scale: A+ 90%+, A 80%+, B 70%+, C 60%+, D 50%+, E 40%+, F below 40%', pass: 40,
      grades: [[90, 'A+'], [80, 'A'], [70, 'B'], [60, 'C'], [50, 'D'], [40, 'E'], [0, 'F']] }
  };
  /** Grade for a percentage; a hair of tolerance so 33.0 from decimal marks never reads as 32.999... */
  function grade(p, scale) { return (SCALES[scale] || SCALES.bise).grades.find(g => p + 1e-9 >= g[0])[1]; }
  function calc(obtained, total, target, scale) {
    if (obtained > total) L.fail('Obtained marks cannot be more than total marks.');
    const p = obtained / total * 100;
    return { pct: p, grade: grade(p, scale), needForTarget: Math.max(0, Math.ceil(target / 100 * total - obtained - 1e-9)) };
  }
  const spec = {
    inputs: [
      { id: 'obtained', label: 'Marks obtained', type: 'number', value: '935' },
      { id: 'total', label: 'Total marks', type: 'number', value: '1100' },
      { id: 'target', label: 'Target percentage (optional)', type: 'number', value: '90' },
      { id: 'subjects', label: 'Or enter marks subject by subject (overrides the totals above)', type: 'rows', rowName: 'subject', columns: [
        { id: 'name', label: 'Subject', placeholder: 'Maths' }, { id: 'got', label: 'Obtained', type: 'number' }, { id: 'of', label: 'Out of', type: 'number' }], value: [] },
      { id: 'scale', label: 'Grading scale', type: 'select', value: 'bise', options: Object.keys(SCALES).map(k => ({ value: k, label: SCALES[k].label })),
        help: 'Boards and universities can change their scales; check your result card.' }
    ],
    compute(v) {
      const scale = v.scale === undefined || v.scale === '' ? 'bise' : v.scale;
      const S = L.choice(SCALES, scale, 'grading scale');
      const subj = (v.subjects || []).filter(s => String(s.got === undefined ? '' : s.got).trim() !== '' || String(s.of === undefined ? '' : s.of).trim() !== '');
      let o, t, table, failed = null;
      if (subj.length) {
        const rows = subj.map((s, i) => {
          const name = String(s.name || '').trim() || 'Subject ' + (i + 1);
          const got = L.num(s.got, name + ' obtained', { min: 0 }), of = L.num(s.of, name + ' out of', { positive: true, max: 1e6 });
          if (got > of) L.fail(`${name}: obtained marks are more than the total.`);
          return [name, got, of, got / of * 100];
        });
        o = L.sum(rows.map(r => r[1])); t = L.sum(rows.map(r => r[2]));
        table = { caption: 'By subject', columns: ['Subject', 'Marks', 'Percentage', 'Grade'], rows: rows.map(r => [r[0], `${L.fmtSmart(r[1])} / ${L.fmtSmart(r[2])}`, L.pct(r[3]), grade(r[3], scale)]) };
        failed = rows.filter(r => r[3] + 1e-9 < S.pass).map(r => r[0]);
      } else {
        o = L.num(v.obtained, 'Marks obtained', { min: 0 });
        t = L.num(v.total, 'Total marks', { positive: true, max: 1e7 });
      }
      const target = L.num(v.target || '0', 'Target', { min: 0, max: 100 });
      const r = calc(o, t, target, scale);
      const items = [{ label: 'Percentage', value: L.pct(r.pct) }, { label: 'Grade', value: r.grade }, { label: 'Marks', value: `${L.fmtSmart(o)} / ${L.fmtSmart(t)}` }];
      if (failed) items.push({ label: `Subjects below ${S.pass}%`, value: failed.length ? failed.join(', ') + ' (a board needs a pass in every subject)' : 'None', highlight: failed.length > 0 });
      if (target) items.push(target / 100 * t > t + 1e-9 ? { label: 'Target', value: 'Not possible' } : { label: 'More marks needed for ' + target + '%', value: r.needForTarget ? String(r.needForTarget) : 'None, already reached' });
      return { items, table, note: 'Grades: ' + S.label.split(': ')[1] + '. Boards and universities can change their scales, so check your result card.' };
    }
  };
  return { meta, spec, calc, grade, SCALES };
});
