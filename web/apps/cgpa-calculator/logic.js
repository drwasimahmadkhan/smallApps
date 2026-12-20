(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'cgpa-calculator', name: 'CGPA Calculator', tagline: 'Cumulative GPA across semesters',
    features: ['Credit-weighted CGPA from each semester\'s GPA and credit hours', '4.0, 5.0 or 10.0 scale', 'Running CGPA after every semester', 'GPA you need in the remaining credit hours to reach a target CGPA'] };

  const blank = x => x === undefined || x === null || String(x).trim() === '';
  const DEC = /^[+-]?(?:\d{1,3}(?:,\d{3})+|\d+)?(?:\.\d*)?$/;
  function num(value, label, opts) {
    const s = String(value === undefined || value === null ? '' : value).trim();
    if (s === '') L.fail(`Enter a number for ${label}.`);
    if (!DEC.test(s) || !/\d/.test(s)) L.fail(`Enter a valid number for ${label} (like 3.25).`);
    const n = L.num(s, label, opts);
    return n === 0 ? 0 : n;
  }

  /** semesters: [{gpa, credits}] -> CGPA = sum(gpa x credits) / sum(credits). */
  function cgpa(semesters) {
    let qp = 0, cr = 0;
    const running = semesters.map(s => { qp += s.gpa * s.credits; cr += s.credits; return qp / cr; });
    if (!cr) L.fail('Add at least one semester with credit hours.');
    return { cgpa: qp / cr, credits: cr, points: qp, running };
  }

  /** GPA needed over `remaining` credits to finish at `target`. */
  function needed(target, r, remaining) { return (target * (r.credits + remaining) - r.points) / remaining; }

  const spec = {
    inputs: [
      { id: 'semesters', label: 'Semesters', type: 'rows', rowName: 'semester', wide: true, columns: [
        { id: 'name', label: 'Semester', placeholder: 'Fall 2025' }, { id: 'gpa', label: 'Semester GPA', type: 'number', placeholder: '3.20' },
        { id: 'credits', label: 'Credit hours', type: 'number', placeholder: '18' }],
        value: [{ name: 'Semester 1', gpa: '3.20', credits: '18' }, { name: 'Semester 2', gpa: '3.50', credits: '17' }, { name: 'Semester 3', gpa: '2.80', credits: '15' }] },
      { id: 'scale', label: 'Grading scale', type: 'select', value: '4', options: [{ value: '4', label: 'Out of 4.0' }, { value: '5', label: 'Out of 5.0' }, { value: '10', label: 'Out of 10.0' }] },
      { id: 'target', label: 'Target CGPA (optional)', type: 'number', value: '3.30' },
      { id: 'remaining', label: 'Credit hours still to take (optional)', type: 'number', value: '20' }
    ],
    compute(v) {
      const scaleS = String(v.scale || '4');
      if (!['4', '5', '10'].includes(scaleS)) L.fail('Choose a grading scale.');
      const max = Number(scaleS);
      const rows = (v.semesters || []).map((s, i) => Object.assign({ row: i + 1 }, s)).filter(s => !blank(s.gpa) || !blank(s.credits));
      if (!rows.length) L.fail('Add at least one semester with its GPA and credit hours.');
      if (rows.length > 20) L.fail('Use at most 20 semesters.');
      const sems = rows.map(s => ({
        name: blank(s.name) ? `Semester ${s.row}` : String(s.name).trim(),
        gpa: num(s.gpa, `Row ${s.row} GPA`, { min: 0, max }),
        credits: num(s.credits, `Row ${s.row} credit hours`, { positive: true, max: 60 })
      }));
      const r = cgpa(sems);
      const f = x => L.fmt(L.round(x, 2));
      const items = [
        { label: 'CGPA', value: `${f(r.cgpa)} / ${max}.0` },
        { label: 'Total credit hours', value: L.fmtSmart(r.credits, 2) },
        { label: 'Total quality points', value: L.fmtSmart(L.round(r.points, 2), 2) },
        { label: 'Plain average of semester GPAs (not your CGPA)', value: f(sems.reduce((a, s) => a + s.gpa, 0) / sems.length) }
      ];
      if (!blank(v.target) || !blank(v.remaining)) {
        if (blank(v.target) || blank(v.remaining)) L.fail('Enter both a target CGPA and the credit hours still to take, or leave both blank.');
        const t = num(v.target, 'Target CGPA', { min: 0, max });
        const rem = num(v.remaining, 'Credit hours still to take', { positive: true, max: 400 });
        const need = needed(t, r, rem);
        let value;
        if (need > max + 1e-9) value = `Not reachable: you would need ${f(need)}, above ${max}.0. The best possible final CGPA is ${f((r.points + max * rem) / (r.credits + rem))}.`;
        else if (need <= 0) value = `Already secured: even 0.00 in the remaining credits finishes at ${f(r.points / (r.credits + rem))}.`;
        else value = `${f(need)} average over the next ${L.fmtSmart(rem, 2)} credit hours`;
        items.push({ label: `GPA needed for a ${f(t)} CGPA`, value });
      }
      return {
        items,
        table: { columns: ['Semester', 'GPA', 'Credit hours', 'Quality points', 'CGPA so far'], rows: sems.map((s, i) => [s.name, f(s.gpa), L.fmtSmart(s.credits, 2), L.fmtSmart(L.round(s.gpa * s.credits, 2), 2), f(r.running[i])]) },
        bars: sems.map(s => ({ label: s.name, value: s.gpa, display: f(s.gpa) })),
        note: 'CGPA weighs each semester by its credit hours, so a heavy semester counts for more than a light one. Results are rounded to 2 decimals; some universities truncate instead, so check your transcript\'s rule.'
      };
    }
  };
  return { meta, spec, cgpa, needed };
});
