(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'grade-curve-calculator', name: 'Grade Curve Calculator', tagline: 'Curve class marks to a target average',
    features: ['Paste names and marks, or just marks', 'Three fair curves: add marks, scale, or close the gap to full marks', 'Nobody goes above full marks or below zero, and the target is still met', 'Rounds to whole or half marks and shows the real new average', 'Pass count before and after'] };

  const METHODS = {
    add: { label: 'Add the same marks to everyone' },
    scale: { label: 'Multiply everyone by the same factor' },
    gap: { label: 'Close everyone\'s gap to full marks by the same share' }
  };
  const ROUNDING = { none: 0, '1': 1, '0.5': 0.5, '0.1': 0.1 };

  /** Lines like "Ali, 45", "Ali: 45", "45", or "45 52 61" on one line. */
  function parseMarks(text, total) {
    const out = [];
    L.lines(text).forEach((raw, i) => {
      const line = raw.trim();
      if (!line) return;
      if (/^[\d.\s,;]+$/.test(line)) {
        line.split(/[\s,;]+/).filter(Boolean).forEach(x => out.push({ name: 'Student ' + (out.length + 1), mark: L.num(x, `the mark on line ${i + 1}`, { min: 0, max: total }) }));
        return;
      }
      const m = /^(.*?)[\s]*[,:\t;=][\s]*([^,:\t;=]*)$/.exec(line) || /^(.*\S)\s+(\S+)$/.exec(line);
      if (!m || !m[1].trim()) L.fail(`Line ${i + 1} should be a name and a mark, like "Ali, 45".`);
      out.push({ name: m[1].trim().slice(0, 60), mark: L.num(m[2].trim(), `the mark on line ${i + 1}`, { min: 0, max: total }) });
    });
    if (!out.length) L.fail('Enter at least one mark.');
    if (out.length > 1000) L.fail('Enter at most 1,000 marks.');
    return out;
  }

  function clamp(x, total) { return Math.min(total, Math.max(0, x)); }
  function mean(a) { return L.sum(a) / a.length; }

  /**
   * The curve for one method with parameter p, already capped to 0..total.
   * add: x + p; scale: x × p; gap: total − (total − x) × p.
   */
  function apply(method, x, p, total) {
    if (method === 'add') return clamp(x + p, total);
    if (method === 'scale') return clamp(x * p, total);
    return clamp(total - (total - x) * p, total);
  }

  /**
   * Finds the curve parameter that makes the capped average equal the target (bisection:
   * the capped average moves one way as the parameter grows). Refuses targets a curve cannot reach.
   */
  function solve(marks, total, target, method) {
    const xs = marks;
    let lo, hi;
    if (method === 'add') { lo = -total; hi = total; }
    else if (method === 'scale') {
      const pos = xs.filter(x => x > 0);
      if (!pos.length) L.fail('Every mark is 0, so scaling cannot change them. Use "Add the same marks" instead.');
      lo = 0; hi = total / Math.min.apply(null, pos);
    } else {
      const below = xs.filter(x => x < total);
      if (!below.length) L.fail('Everyone already has full marks.');
      lo = 0; hi = total / (total - Math.max.apply(null, below));
    }
    const f = p => mean(xs.map(x => apply(method, x, p, total)));
    let a = f(lo), b = f(hi);
    const rising = method !== 'gap';
    const min = Math.min(a, b), max = Math.max(a, b);
    if (target > max + 1e-9 || target < min - 1e-9) {
      const why = method === 'scale' && max < total ? ' because students with 0 stay at 0 when marks are multiplied' : '';
      L.fail(`This curve can only give an average between ${L.fmtSmart(min, 2)} and ${L.fmtSmart(max, 2)}${why}.`);
    }
    for (let i = 0; i < 200; i++) {
      const mid = (lo + hi) / 2, m = f(mid);
      if ((m < target) === rising) lo = mid; else hi = mid;
    }
    return (lo + hi) / 2;
  }

  function roundTo(x, step, total) { return step ? clamp(L.round(Math.round(x / step + 1e-9) * step, 4), total) : x; }

  function curve(students, total, target, method, step) {
    const xs = students.map(s => s.mark);
    const p = solve(xs, total, target, method);
    const curved = xs.map(x => roundTo(apply(method, x, p, total), step, total));
    return { p, curved, before: mean(xs), after: mean(curved) };
  }

  const spec = {
    inputs: [
      { id: 'marks', label: 'Marks (one student per line)', type: 'textarea', rows: 7, value: 'Ali, 45\nSara, 62\nBilal, 38\nHina, 71\nUsman, 55', help: 'Write "Name, mark" on each line, or just the marks separated by spaces.' },
      { id: 'total', label: 'Out of (full marks)', type: 'number', value: '100' },
      { id: 'target', label: 'Target class average (marks)', type: 'number', value: '60' },
      { id: 'method', label: 'How to curve', type: 'select', value: 'add', options: Object.keys(METHODS).map(k => ({ value: k, label: METHODS[k].label })) },
      { id: 'round', label: 'Round curved marks to', type: 'select', value: '1', options: [{ value: '1', label: 'Whole marks' }, { value: '0.5', label: 'Half marks' }, { value: '0.1', label: 'One decimal' }, { value: 'none', label: 'No rounding' }] },
      { id: 'pass', label: 'Pass mark (optional)', type: 'number', value: '50' }
    ],
    compute(v) {
      const total = L.num(v.total, 'Full marks', { positive: true, max: 10000 });
      const target = L.num(v.target, 'Target average', { min: 0, max: total });
      const method = v.method || 'add';
      L.choice(METHODS, method, 'curve');
      const step = L.choice(ROUNDING, v.round === undefined || v.round === '' ? '1' : v.round, 'rounding');
      const passText = v.pass === undefined || v.pass === null ? '' : String(v.pass).trim();
      const pass = passText === '' ? null : L.num(passText, 'Pass mark', { min: 0, max: total });
      const students = parseMarks(v.marks, total);
      const c = curve(students, total, target, method, step);
      const show = x => L.fmtSmart(x, 2);
      const how = method === 'add' ? (c.p >= 0 ? '+' : '−') + show(Math.abs(c.p)) + ' marks each'
        : method === 'scale' ? '× ' + L.fmtSmart(c.p, 4)
          : 'gap to full marks × ' + L.fmtSmart(c.p, 4);
      const capped = students.filter((s, i) => method !== 'gap' && Math.abs(apply(method, s.mark, c.p, total) - (method === 'add' ? s.mark + c.p : s.mark * c.p)) > 1e-9).length;
      const items = [
        { label: 'New class average', value: show(c.after) + ' / ' + show(total) + ' (' + L.pct(c.after / total * 100, 1) + ')' },
        { label: 'Old class average', value: show(c.before) + ' / ' + show(total) + ' (' + L.pct(c.before / total * 100, 1) + ')' },
        { label: 'Curve applied', value: how },
        { label: 'Highest and lowest after', value: show(Math.max.apply(null, c.curved)) + ' and ' + show(Math.min.apply(null, c.curved)) }
      ];
      if (pass !== null) {
        const n = a => a.filter(x => x >= pass - 1e-9).length;
        items.push({ label: 'Passing (' + show(pass) + ' or more)', value: n(students.map(s => s.mark)) + ' before, ' + n(c.curved) + ' after, of ' + students.length });
      }
      const notes = [];
      if (capped) notes.push(`${capped} student${capped === 1 ? ' was' : 's were'} capped at ${method === 'add' && c.p < 0 ? '0' : 'full marks'}; the others got a little more so the average still meets the target.`);
      if (step && Math.abs(c.after - target) > 1e-9) notes.push('Rounding moves the average slightly from the target.');
      if (target < c.before) notes.push('The target is below the current average, so marks go down.');
      return {
        items,
        table: { caption: 'Curved marks', columns: ['Student', 'Original', 'Curved', 'Change', 'Percent'],
          rows: students.map((s, i) => [s.name, show(s.mark), show(c.curved[i]), (c.curved[i] - s.mark >= 0 ? '+' : '−') + show(Math.abs(c.curved[i] - s.mark)), L.pct(c.curved[i] / total * 100, 1)]) },
        note: notes.join(' ')
      };
    }
  };
  return { meta, spec, parseMarks, solve, curve, apply };
});
