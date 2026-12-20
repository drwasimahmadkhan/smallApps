(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'goal-planner-okr', name: 'Goal Planner (OKR)', tagline: 'Objectives with key results and progress',
    features: ['Key results measured from a start value to a target, rising or falling (cut costs, run faster)',
      'Objective score is the weighted average of its key results, graded 0.0 to 1.0',
      'Compares progress with how much of the period has passed: on track, a bit behind or behind',
      'Shows how much each key result still needs per week to finish on time'] };

  const str = x => String(x === undefined || x === null ? '' : x).trim();
  const MAX_ROWS = 200;

  /** Share of the way from start to target, not clamped (can be below 0 or above 1). */
  function progress(start, target, current) { return (current - start) / (target - start); }

  function status(p, expected) {
    if (p >= 1) return 'Done';
    if (expected === null) return '—';
    if (expected <= 0) return 'Period not started';
    if (p >= expected) return 'On track';
    if (p >= expected - 0.2) return 'A bit behind';
    return 'Behind';
  }

  function readKRs(rows) {
    if (rows.length > MAX_ROWS) L.fail(`Keep the plan to ${MAX_ROWS} key results or fewer.`);
    let objective = '';
    const out = [];
    rows.forEach((r, i) => {
      const cells = ['kr', 'start', 'target', 'current'].map(k => str(r[k]));
      if (!str(r.objective) && cells.every(c => !c)) return;
      const lab = `Row ${i + 1}`;
      if (str(r.objective)) objective = str(r.objective);
      if (!objective) L.fail(`${lab}: type the objective (later rows of the same objective can leave it blank).`);
      if (!cells[0]) L.fail(`${lab}: describe the key result.`);
      const start = L.num(r.start, `${lab} start value`, { min: -1e12, max: 1e12 });
      const target = L.num(r.target, `${lab} target`, { min: -1e12, max: 1e12 });
      const current = L.num(r.current, `${lab} current value`, { min: -1e12, max: 1e12 });
      if (target === start) L.fail(`${lab}: the target must differ from the start value.`);
      const weight = str(r.weight) ? L.num(r.weight, `${lab} weight`, { min: 0.01, max: 100 }) : 1;
      out.push({ objective, kr: cells[0], start, target, current, weight, p: progress(start, target, current) });
    });
    return out;
  }

  const spec = {
    inputs: [
      { id: 'krs', label: 'Key results', type: 'rows', rowName: 'key result', wide: true, columns: [
        { id: 'objective', label: 'Objective (blank = same as above)', placeholder: 'Get fit' },
        { id: 'kr', label: 'Key result', placeholder: 'Run 5 km in 28 min' },
        { id: 'start', label: 'Start', type: 'number' },
        { id: 'target', label: 'Target', type: 'number' },
        { id: 'current', label: 'Now', type: 'number' },
        { id: 'weight', label: 'Weight', type: 'number', value: '1' }],
        value: [
          { objective: 'Get fit', kr: '5 km run time (minutes)', start: '35', target: '28', current: '31', weight: '1' },
          { objective: '', kr: 'Workouts done', start: '0', target: '48', current: '36', weight: '1' },
          { objective: 'Build savings', kr: 'Emergency fund (Rs)', start: '0', target: '300,000', current: '120,000', weight: '1' }] },
      { id: 'from', label: 'Period starts', type: 'date', value: '2026-10-01' },
      { id: 'to', label: 'Period ends (last day)', type: 'date', value: '2026-12-31' },
      { id: 'today', label: 'Today (blank = this device\'s date)', type: 'date', value: '' }
    ],
    compute(v) {
      const krs = readKRs(Array.isArray(v.krs) ? v.krs : []);
      if (!krs.length) L.fail('Add at least one key result with a start, target and current value.');
      const from = L.parseDate(v.from, 'the period start'), to = L.parseDate(v.to, 'the period end');
      if (to < from) L.fail('The period must end on or after the day it starts.');
      const today = L.parseDate(str(v.today) || L.todayISO(), 'today');
      const totalDays = L.daysBetween(from, to) + 1;
      const elapsedDays = Math.min(totalDays, Math.max(0, L.daysBetween(from, today) + 1));
      const expected = elapsedDays / totalDays;
      const daysLeft = Math.max(0, L.daysBetween(today < from ? L.addDays(from, -1) : today, to));
      const objectives = [];
      for (const k of krs) {
        let o = objectives.find(x => x.name === k.objective);
        if (!o) { o = { name: k.objective, w: 0, sum: 0 }; objectives.push(o); }
        const capped = Math.min(1, Math.max(0, k.p));
        o.w += k.weight; o.sum += capped * k.weight;
      }
      objectives.forEach(o => { o.score = o.sum / o.w; });
      const overall = L.sum(objectives.map(o => o.score)) / objectives.length;
      const onTrack = krs.filter(k => ['On track', 'Done'].includes(status(k.p, expected))).length;
      const perWeek = k => {
        if (k.p >= 1) return 'Reached';
        if (daysLeft === 0) return 'Period over';
        return L.fmtSmart((k.target - k.current) / (daysLeft / 7), 2);
      };
      const pctText = p => L.fmt(p * 100, 0) + '%' + (p > 1 ? ' (beyond target)' : p < 0 ? ' (moved away from target)' : '');
      return {
        items: [
          { label: 'Overall progress', value: `${L.fmt(overall * 100, 0)}% (score ${L.fmt(overall, 1)} of 1.0)` },
          { label: 'Time passed', value: `${L.fmt(expected * 100, 0)}% (day ${elapsedDays} of ${totalDays}, ${daysLeft} day${daysLeft === 1 ? '' : 's'} left)` },
          { label: 'Key results on track or done', value: `${onTrack} of ${krs.length}` },
          ...objectives.map(o => ({ label: o.name, value: `${L.fmt(o.score * 100, 0)}% (score ${L.fmt(o.score, 1)})` }))
        ],
        bars: objectives.map(o => ({ label: o.name, value: o.score * 100, max: 100, display: L.fmt(o.score * 100, 0) + '%' })),
        table: { caption: 'Key results', columns: ['Objective', 'Key result', 'Progress', 'Status', 'Change still needed per week'],
          rows: krs.map(k => [k.objective, k.kr, pctText(k.p), status(k.p, expected), perWeek(k)]) },
        note: 'Progress = (now - start) / (target - start), so falling targets such as a faster run time or lower costs work too. Scores count each key result up to 100% at most. Grading habit in OKRs: 0.7 or more at the end is good; 1.0 every time means the targets were too easy.'
      };
    }
  };
  return { meta, spec, progress, status, readKRs };
});
