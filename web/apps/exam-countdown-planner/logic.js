(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'exam-countdown-planner',
    name: 'Exam Countdown Planner',
    tagline: 'Days left and a study plan per subject',
    features: ['Days left to each exam, counted from the date you choose', 'Day-by-day study plan in half-hour steps that fits every subject in before its own exam',
      'Subjects with sooner exams and more work left get more time each day', 'Warns when the hours you need do not fit, and by how much, before which exam',
      'A weekly day off (Sunday, Friday or the weekend) is left free']
  };

  const OFF = { none: [], sun: [0], fri: [5], weekend: [0, 6] };
  const OFF_LABEL = { none: 'No day off', sun: 'Sunday off', fri: 'Friday off', weekend: 'Saturday and Sunday off' };
  const MAX_DAYS = 366;
  const short = d => `${L.WEEKDAYS[d.getUTCDay()].slice(0, 3)} ${d.getUTCDate()} ${L.MONTHS[d.getUTCMonth()].slice(0, 3)}`;
  const hrs = halves => { const h = halves / 2; return (Number.isInteger(h) ? String(h) : h.toFixed(1)) + ' h'; };

  /**
   * Plan study in half-hour slots. subjects: [{name, exam (Date), need (half-hours)}].
   * A subject is studied only on study days before its exam day. Each slot goes to the subject with the
   * most hours left per study day left (ties: sooner exam). If that ever misses a deadline that could be
   * met, the plan falls back to earliest-exam-first, which always meets every deadline that can be met.
   */
  function plan(today, perDay, offDays, subjects) {
    const last = subjects.reduce((m, s) => (s.exam > m ? s.exam : m), today);
    const days = [];
    for (let d = today; d < last; d = L.addDays(d, 1)) if (!offDays.includes(d.getUTCDay())) days.push(d);
    // days is in date order, so the study days before exam i are days[0 .. end[i] - 1].
    const end = subjects.map(s => days.filter(d => d < s.exam).length);
    function run(urgent) {
      const left = subjects.map(s => s.need);
      const out = days.map(d => ({ date: d, slots: subjects.map(() => 0) }));
      days.forEach((d, di) => {
        for (let k = 0; k < perDay; k++) {
          let best = -1, bestKey = null;
          subjects.forEach((s, i) => {
            if (left[i] <= 0 || !(d < s.exam)) return;
            const key = urgent ? [-left[i] / (end[i] - di), s.exam.getTime(), i] : [s.exam.getTime(), 0, i];
            if (bestKey === null || key[0] < bestKey[0] - 1e-12 || (Math.abs(key[0] - bestKey[0]) <= 1e-12 && (key[1] < bestKey[1] || (key[1] === bestKey[1] && key[2] < bestKey[2])))) { best = i; bestKey = key; }
          });
          if (best < 0) break;
          left[best]--; out[di].slots[best]++;
        }
      });
      return { days: out, left };
    }
    // Can every subject be ready in time? Check exams in date order against the hours available before each.
    const order = subjects.map((s, i) => i).sort((a, b) => subjects[a].exam - subjects[b].exam);
    let needSoFar = 0, shortfall = null;
    for (const i of order) {
      needSoFar += subjects[i].need;
      const cap = days.filter(d => d < subjects[i].exam).length * perDay;
      if (needSoFar > cap && !shortfall) shortfall = { subject: subjects[i], missing: needSoFar - cap, cap };
    }
    let r = run(true);
    if (!shortfall && r.left.some(x => x > 0)) r = run(false);
    return Object.assign(r, { shortfall, studyDays: days.length });
  }

  function defaultRows() {
    const t = L.parseDate(L.todayISO());
    const at = n => L.formatDate(L.addDays(t, n));
    return [{ subject: 'Mathematics', exam: at(19), hours: '20' }, { subject: 'Physics', exam: at(22), hours: '15' }, { subject: 'English', exam: at(26), hours: '10' }];
  }

  const spec = {
    inputs: [
      { id: 'today', label: 'Start planning from', type: 'date', value: () => L.todayISO() },
      { id: 'perDay', label: 'Study hours per day', type: 'number', value: '3', help: 'In half-hour steps, like 2.5.' },
      { id: 'off', label: 'Weekly day off', type: 'select', value: 'sun', options: Object.keys(OFF).map(k => ({ value: k, label: OFF_LABEL[k] })) },
      { id: 'subjects', label: 'Exams', type: 'rows', rowName: 'subject', wide: true, columns: [
        { id: 'subject', label: 'Subject', placeholder: 'Chemistry' }, { id: 'exam', label: 'Exam date', type: 'date' },
        { id: 'hours', label: 'Study hours needed', type: 'number', placeholder: '12' }], value: defaultRows }
    ],
    compute(v) {
      const today = L.parseDate(v.today, 'the start date', { minYear: 2000, maxYear: 2200 });
      const perDayH = L.num(v.perDay, 'Study hours per day', { positive: true, max: 16 });
      if (!Number.isInteger(perDayH * 2)) L.fail('Study hours per day must be in half-hour steps, like 2 or 2.5.');
      const offKey = v.off === undefined || v.off === '' ? 'none' : v.off;
      const offDays = L.choice(OFF, offKey, 'day off');
      const blank = x => String(x === undefined || x === null ? '' : x).trim() === '';
      const passed = [], subjects = [];
      const seen = new Set();
      (v.subjects || []).forEach((r, i) => {
        if (blank(r.subject) && blank(r.exam) && blank(r.hours)) return;
        const n = i + 1;
        const name = String(r.subject || '').trim().slice(0, 60);
        if (!name) L.fail(`Row ${n}: give the subject a name.`);
        if (seen.has(name.toLowerCase())) L.fail(`${name} is listed twice.`);
        seen.add(name.toLowerCase());
        if (blank(r.exam)) L.fail(`${name}: choose the exam date.`);
        const exam = L.parseDate(r.exam, `the exam date of ${name}`, { minYear: 2000, maxYear: 2200 });
        const h = L.num(r.hours, `study hours for ${name}`, { min: 0, max: 1000 });
        if (!Number.isInteger(h * 2)) L.fail(`Study hours for ${name} must be in half-hour steps, like 12 or 12.5.`);
        if (exam < today) { passed.push(name); return; }
        subjects.push({ name, exam, need: h * 2 });
      });
      if (!subjects.length) {
        if (passed.length) return { items: [{ label: 'Upcoming exams', value: 'None: every exam date is before the start date' }, { label: 'Already passed', value: passed.join(', ') }, { label: 'Next step', value: 'Add your next exams with their dates' }] };
        L.fail('Add at least one exam with its date.');
      }
      const span = L.daysBetween(today, subjects.reduce((m, s) => (s.exam > m ? s.exam : m), today));
      if (span > MAX_DAYS) L.fail(`Plan at most a year ahead (${MAX_DAYS} days); the last exam is ${span} days away.`);
      const p = plan(today, perDayH * 2, offDays, subjects);
      const planned = subjects.map((s, i) => p.days.reduce((a, d) => a + d.slots[i], 0));
      const first = subjects.slice().sort((a, b) => a.exam - b.exam)[0];
      const totalNeed = L.sum(subjects.map(s => s.need));
      const daysLeft = s => L.daysBetween(today, s.exam);
      const studyDays = s => p.days.filter(d => d.date < s.exam).length;
      const sorted = subjects.map((s, i) => ({ s, i })).sort((a, b) => a.s.exam - b.s.exam || a.i - b.i);
      const lines = p.days.filter(d => d.slots.some(x => x > 0)).map(d => `${short(d.date)}: ` + d.slots.map((x, i) => (x ? `${subjects[i].name} ${hrs(x)}` : '')).filter(Boolean).join(', '));
      const examLines = sorted.map(({ s }) => `${short(s.exam)}: ${s.name} exam`);
      const firstLeft = daysLeft(first);
      const items = [
        { label: `Days to the first exam (${first.name})`, value: firstLeft === 0 ? 'Today' : `${firstLeft} day${firstLeft === 1 ? '' : 's'} (${L.longDate(first.exam)})` },
        { label: 'Hours needed / hours you have', value: `${hrs(totalNeed)} / ${hrs(p.studyDays * perDayH * 2)} over ${p.studyDays} study day${p.studyDays === 1 ? '' : 's'}` },
        { label: 'Study done by', value: lines.length ? `${short(p.days.filter(d => d.slots.some(x => x > 0)).pop().date)}${p.shortfall ? '' : '; any days after that are spare for revision'}` : '—' },
        { label: 'Plan fits?', value: p.shortfall && p.shortfall.cap === 0 ? `No: there are no study days left before the ${p.shortfall.subject.name} exam` : p.shortfall ? `No: ${hrs(p.shortfall.missing)} short before the ${p.shortfall.subject.name} exam. Study more hours a day, drop the day off, or trim the hours needed.` : 'Yes, every subject is covered before its exam', highlight: !!p.shortfall }
      ];
      return {
        items,
        table: { caption: 'Per subject', columns: ['Subject', 'Exam', 'Days left', 'Study days before it', 'Hours needed', 'Hours planned', 'Average per study day'],
          rows: sorted.map(({ s, i }) => [s.name, L.formatDate(s.exam), daysLeft(s), studyDays(s), hrs(s.need), hrs(planned[i]),
            studyDays(s) ? L.fmt(s.need / 2 / studyDays(s), 1) + ' h' : '—']) },
        text: 'Study plan\n' + (lines.length ? lines.join('\n') : '(nothing to study: no hours needed or no study days left)') + '\n\nExams\n' + examLines.join('\n'),
        bars: sorted.map(({ s, i }) => ({ label: s.name, value: planned[i] / 2, max: s.need / 2 || 1, display: `${hrs(planned[i])} of ${hrs(s.need)}` })),
        note: (passed.length ? `Left out (exam before the start date): ${passed.join(', ')}. ` : '') +
          'The exam day itself is not used for study. Hours are planned in half-hour steps; take short breaks between them.'
      };
    }
  };
  return { meta, spec, plan, defaultRows };
});
