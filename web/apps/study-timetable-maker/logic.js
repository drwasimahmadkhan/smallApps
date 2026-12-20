(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'study-timetable-maker',
    name: 'Study Timetable Maker',
    tagline: 'Weekly study schedule by subject priority',
    features: ['Give each subject a priority from 1 to 5; higher priority gets more sessions each week', 'Set your free study hours for each day, Monday to Sunday',
      'Sessions with breaks and clock times, starting when you choose', 'Spreads each subject over different days instead of piling it on one day',
      'Weekly hours per subject, and a timetable you can print or download']
  };

  const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];
  const PRIORITY = { 5: 'Top', 4: 'High', 3: 'Medium', 2: 'Low', 1: 'Lowest' };

  function clock(min) { return `${String(Math.floor(min / 60)).padStart(2, '0')}:${String(min % 60).padStart(2, '0')}`; }

  /** Sessions that fit in `minutes` with a break between sessions (no break after the last). */
  function sessionsInDay(minutes, len, brk) { return minutes < len ? 0 : Math.floor((minutes + brk) / (len + brk)); }

  /** Whole sessions per subject in proportion to priority (largest remainder; ties go to higher priority, then list order). */
  function share(total, weights) {
    const sum = L.sum(weights);
    const exact = weights.map(w => total * w / sum);
    const out = exact.map(Math.floor);
    let left = total - L.sum(out);
    const order = exact.map((x, i) => i).sort((a, b) => (exact[b] - out[b]) - (exact[a] - out[a]) || weights[b] - weights[a] || a - b);
    for (const i of order) { if (left <= 0) break; out[i]++; left--; }
    return out;
  }

  /** Fill each day's slots: the subject with the most sessions left that is not yet on that day (repeats only when unavoidable, never back to back if avoidable). */
  function arrange(perDay, counts, weights) {
    const left = counts.slice();
    return perDay.map(n => {
      const today = [];
      for (let k = 0; k < n; k++) {
        const pick = cands => cands.sort((a, b) => left[b] - left[a] || weights[b] - weights[a] || a - b)[0];
        const all = left.map((x, i) => i).filter(i => left[i] > 0);
        if (!all.length) break;
        const fresh = all.filter(i => !today.includes(i));
        const notLast = all.filter(i => i !== today[today.length - 1]);
        const i = pick(fresh.length ? fresh : notLast.length ? notLast : all);
        today.push(i); left[i]--;
      }
      return today;
    });
  }

  function readHours(text) {
    const parts = String(text === undefined || text === null ? '' : text).split(/[\s,;]+/).filter(Boolean);
    if (parts.length !== 7) L.fail(`Give 7 numbers of hours, Monday to Sunday (you gave ${parts.length}), like 2, 2, 2, 2, 1.5, 4, 0.`);
    return parts.map((p, i) => L.num(p, `hours on ${DAYS[i]}`, { min: 0, max: 16 }));
  }

  function readTime(t) {
    const m = /^(\d{1,2}):(\d{2})$/.exec(String(t === undefined || t === null ? '' : t).trim());
    if (!m || Number(m[1]) > 23 || Number(m[2]) > 59) L.fail('Enter the start time like 16:30.');
    return Number(m[1]) * 60 + Number(m[2]);
  }

  const spec = {
    inputs: [
      { id: 'subjects', label: 'Subjects', type: 'rows', rowName: 'subject', wide: true, columns: [
        { id: 'subject', label: 'Subject', placeholder: 'Biology' },
        { id: 'priority', label: 'Priority', type: 'select', value: '3', options: [5, 4, 3, 2, 1].map(k => ({ value: String(k), label: `${k} – ${PRIORITY[k]}` })) }],
        value: [{ subject: 'Mathematics', priority: '5' }, { subject: 'Physics', priority: '4' }, { subject: 'Chemistry', priority: '4' }, { subject: 'English', priority: '3' }, { subject: 'Urdu', priority: '2' }] },
      { id: 'hours', label: 'Study hours each day, Monday to Sunday', type: 'text', value: '2, 2, 2, 2, 1.5, 3, 0', wide: true, help: 'Seven numbers. 0 means a day off.' },
      { id: 'len', label: 'Session length', type: 'select', value: '45', options: [{ value: '30', label: '30 minutes' }, { value: '45', label: '45 minutes' }, { value: '60', label: '1 hour' }, { value: '90', label: '1 hour 30 minutes' }] },
      { id: 'brk', label: 'Break between sessions (minutes)', type: 'number', value: '10' },
      { id: 'start', label: 'Start time each day', type: 'time', value: '16:00' }
    ],
    compute(v) {
      const len = L.choice({ 30: 30, 45: 45, 60: 60, 90: 90 }, v.len === undefined || v.len === '' ? '45' : String(v.len), 'session length');
      const brk = L.num(v.brk, 'Break between sessions', { integer: true, min: 0, max: 60 });
      const start = readTime(v.start);
      const hours = readHours(v.hours);
      const subjects = [];
      const seen = new Set();
      (v.subjects || []).forEach((r, i) => {
        const name = String(r.subject || '').trim().slice(0, 60);
        if (!name) return;
        if (seen.has(name.toLowerCase())) L.fail(`${name} is listed twice.`);
        seen.add(name.toLowerCase());
        subjects.push({ name, w: L.num(r.priority === undefined || r.priority === '' ? '3' : r.priority, `the priority of ${name}`, { integer: true, min: 1, max: 5 }) });
      });
      if (!subjects.length) L.fail('Add at least one subject.');
      if (subjects.length > 20) L.fail('At most 20 subjects.');
      const perDay = hours.map(h => sessionsInDay(Math.round(h * 60), len, brk));
      hours.forEach((h, d) => {
        const n = perDay[d];
        if (n && start + n * len + (n - 1) * brk > 24 * 60) L.fail(`${DAYS[d]}: ${n} sessions from ${clock(start)} would run past midnight. Start earlier or study fewer hours.`);
      });
      const total = L.sum(perDay);
      if (!total) L.fail(`No ${len}-minute session fits in the hours given. Add study hours or choose shorter sessions.`);
      const counts = share(total, subjects.map(s => s.w));
      const days = arrange(perDay, counts, subjects.map(s => s.w));
      const rows = [];
      days.forEach((list, d) => list.forEach((i, k) => {
        const t = start + k * (len + brk);
        rows.push([DAYS[d], `${clock(t)}–${clock(t + len)}`, subjects[i].name]);
      }));
      const unused = hours.map((h, d) => Math.round(h * 60) - (perDay[d] ? perDay[d] * len + (perDay[d] - 1) * brk : 0));
      const left = subjects.filter((s, i) => counts[i] === 0).map(s => s.name);
      const fmtH = m => L.fmtSmart(m / 60, 2) + ' h';
      const text = days.map((list, d) => `${DAYS[d].padEnd(10)} ${list.length ? list.map(i => subjects[i].name).join(' · ') : '(free)'}`).join('\n');
      return {
        items: [
          { label: 'Sessions a week', value: `${total} × ${len} min = ${fmtH(total * len)} of study` },
          { label: 'Per subject', value: subjects.map((s, i) => `${s.name} ${counts[i]}`).join(', ') },
          { label: 'Days with study', value: `${perDay.filter(Boolean).length} of 7` },
          { label: 'Time left over (too short for a session)', value: unused.some(x => x > 0) ? DAYS.map((d, i) => (unused[i] > 0 ? `${d.slice(0, 3)} ${unused[i]} min` : '')).filter(Boolean).join(', ') : 'None' }
        ],
        bars: subjects.map((s, i) => ({ label: s.name, value: counts[i] * len / 60, display: `${counts[i]} × ${len} min = ${fmtH(counts[i] * len)}` })),
        text,
        table: { caption: 'Weekly timetable', columns: ['Day', 'Time', 'Subject'], rows },
        note: (left.length ? `Not enough sessions for every subject: ${left.join(', ')} got none this week. Add hours or shorten sessions. ` : '') +
          'Sessions are shared in proportion to priority (priority 4 gets twice the sessions of priority 2, as near as whole sessions allow).'
      };
    }
  };
  return { meta, spec, share, arrange, sessionsInDay };
});
