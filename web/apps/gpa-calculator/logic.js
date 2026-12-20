(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'gpa-calculator', name: 'GPA Calculator', tagline: 'Semester GPA from grades and credit hours',
    features: ['Letter grades or grade points', 'Common 4.0 scale (HEC Pakistan style) built in', 'Credit-weighted average', 'New cumulative GPA (CGPA) from your previous CGPA and credits'] };
  const SCALE = { 'A+': 4, 'A': 4, 'A-': 3.67, 'B+': 3.33, 'B': 3, 'B-': 2.67, 'C+': 2.33, 'C': 2, 'C-': 1.67, 'D+': 1.33, 'D': 1, 'F': 0 };
  function points(grade) {
    const g = String(grade).trim().toUpperCase();
    if (g in SCALE) return SCALE[g];
    if (!/^(\d+\.?\d*|\.\d+)$/.test(g)) return null; // plain decimals only: no 0x3, 1e0 or Infinity
    const n = Number(g);
    return n >= 0 && n <= 4 ? n : null;
  }
  // L.num also reads 0x/0b/0o forms; only plain decimal numbers are accepted here.
  function num(value, label, opts) {
    const s = String(value === undefined || value === null ? '' : value).trim().replace(/,/g, '');
    if (s !== '' && !/^[+-]?(\d+\.?\d*|\.\d+)(e[+-]?\d+)?$/i.test(s)) L.fail(`Enter a valid number for ${label}.`);
    return L.num(value, label, opts);
  }
  function gpa(courses) {
    let pts = 0, cr = 0;
    courses.forEach((c, i) => {
      const row = c.row === undefined ? i + 1 : c.row; // the row number the user sees
      const p = points(c.grade);
      if (p === null) L.fail(`Row ${row}: grade "${c.grade}" is not recognised (use A, B+, ... or 0 to 4).`);
      const h = num(c.credits, `Row ${row} credit hours`, { positive: true, max: 30 });
      pts += p * h; cr += h;
    });
    if (!cr) L.fail('Add at least one course.');
    return { gpa: pts / cr, credits: cr, points: pts };
  }
  /** Cumulative GPA: old quality points plus this semester's, over all credits. */
  function cgpa(prevGpa, prevCredits, sem) { return (prevGpa * prevCredits + sem.points) / (prevCredits + sem.credits); }
  const spec = {
    inputs: [{ id: 'courses', label: 'Courses', type: 'rows', rowName: 'course', columns: [
      { id: 'name', label: 'Course', placeholder: 'Calculus' }, { id: 'grade', label: 'Grade', placeholder: 'A- or 3.67' }, { id: 'credits', label: 'Credit hours', type: 'number' }],
      value: [{ name: 'Calculus', grade: 'A', credits: '3' }, { name: 'Physics', grade: 'B+', credits: '4' }, { name: 'English', grade: 'A-', credits: '2' }] },
      { id: 'prevGpa', label: 'Previous CGPA (optional)', type: 'number', value: '' },
      { id: 'prevCredits', label: 'Credit hours already completed (optional)', type: 'number', value: '' }],
    compute(v) {
      const rows = (v.courses || []).map((c, i) => Object.assign({}, c, { row: i + 1 }))
        .filter(c => String(c.grade === undefined ? '' : c.grade).trim() || String(c.credits === undefined ? '' : c.credits).trim());
      const r = gpa(rows);
      const items = [{ label: 'Semester GPA', value: L.fmt(L.round(r.gpa, 2)) }, { label: 'Credit hours', value: L.fmtSmart(r.credits) }, { label: 'Quality points', value: L.fmt(r.points) }];
      const blank = x => x === undefined || x === null || String(x).trim() === '';
      if (!blank(v.prevGpa) || !blank(v.prevCredits)) {
        if (blank(v.prevGpa) || blank(v.prevCredits)) L.fail('Enter both your previous CGPA and the credit hours it covers.');
        const pg = num(v.prevGpa, 'Previous CGPA', { min: 0, max: 4 }), pc = num(v.prevCredits, 'Credit hours completed', { min: 0, max: 1000 });
        const c = cgpa(pg, pc, r);
        items.splice(1, 0, { label: 'New CGPA', value: L.fmt(L.round(c, 2)), highlight: true }, { label: 'Total credit hours', value: L.fmtSmart(pc + r.credits) });
      }
      return { items, highlightFirst: true,
        table: { columns: ['Course', 'Grade', 'Points', 'Credits'], rows: rows.map(c => [c.name || 'Course ' + c.row, String(c.grade).trim().toUpperCase(), L.fmt(points(c.grade)), String(c.credits)]) },
        note: 'Scale: A/A+ 4.0, A- 3.67, B+ 3.33, B 3.0, B- 2.67, C+ 2.33, C 2.0, C- 1.67, D+ 1.33, D 1.0, F 0. Check your university\'s own scale.' };
    }
  };
  return { meta, spec, gpa, points, cgpa };
});
