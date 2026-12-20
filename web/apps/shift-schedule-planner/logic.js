(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'shift-schedule-planner', name: 'Shift Schedule Planner', tagline: 'Rotate staff shifts across a week',
    features: ['Any shifts (for example Morning, Evening, Night) and any number of people per shift', 'Forward rotation: morning, then evening, then night, then a day off', 'Spreads days off evenly; continue with week 2, 3 and so on', 'Per-person count of shifts and days off'] };

  const blank = x => x === undefined || x === null || String(x).trim() === '';
  function whole(value, label, min, max) {
    const s = String(value === undefined || value === null ? '' : value).trim();
    if (s === '') L.fail(`Enter ${label}.`);
    if (!/^\d+$/.test(s)) L.fail(`${label} must be a whole number like ${min === 0 ? 1 : min}.`);
    return L.num(s, label, { min, max, integer: true });
  }
  const list = s => String(s || '').split(/[,\n]/).map(x => x.trim()).filter(Boolean);
  function unique(names, what) {
    const seen = new Set();
    for (const n of names) {
      const k = n.toLowerCase();
      if (seen.has(k)) L.fail(`"${n}" appears twice in the ${what} list. Use different names.`);
      seen.add(k);
    }
  }

  /**
   * Rotation: a cycle of positions [shift 1 x perShift, shift 2 x perShift, ..., Off x spare].
   * On rotation day g, person i takes position (i + g) mod staff, so everyone moves
   * forward one position a day and walks through every shift and every day off.
   */
  function plan(staff, shifts, perShift, start, week, days) {
    const slots = shifts.length * perShift;
    if (staff.length < slots) L.fail(`You need at least ${slots} people to fill ${shifts.length} shift(s) of ${perShift}; only ${staff.length} listed.`);
    const cycle = [];
    shifts.forEach((s, k) => { for (let j = 0; j < perShift; j++) cycle.push(k); });
    while (cycle.length < staff.length) cycle.push(-1); // -1 = day off
    const n = staff.length;
    const out = [];
    const count = staff.map(() => ({ shifts: shifts.map(() => 0), off: 0 }));
    for (let d = 0; d < (days || 7); d++) {
      const g = (week - 1) * 7 + d;
      const date = L.addDays(start, d);
      const byShift = shifts.map(() => []), off = [];
      staff.forEach((p, i) => {
        const pos = cycle[(i + g) % n];
        if (pos < 0) { off.push(p); count[i].off++; } else { byShift[pos].push(p); count[i].shifts[pos]++; }
      });
      out.push({ date, byShift, off });
    }
    return { days: out, count, offPerDay: n - slots };
  }

  const spec = {
    inputs: [
      { id: 'staff', label: 'Staff (one per line or comma separated)', type: 'textarea', rows: 4, value: 'Ali, Sara, Bilal, Hina, Usman, Ayesha, Kamran' },
      { id: 'shifts', label: 'Shifts in rotation order (comma separated)', type: 'text', value: 'Morning 8am-4pm, Evening 4pm-12am, Night 12am-8am', wide: true },
      { id: 'perShift', label: 'People needed on each shift', type: 'number', value: '2' },
      { id: 'start', label: 'Week starts on (blank = today)', type: 'date', value: '' },
      { id: 'week', label: 'Week of the rotation (2 continues from week 1)', type: 'number', value: '1' }
    ],
    compute(v) {
      const staff = list(v.staff), shifts = list(v.shifts);
      if (!staff.length) L.fail('List the staff to schedule.');
      if (staff.length > 60) L.fail('Use at most 60 people.');
      if (!shifts.length) L.fail('List at least one shift, for example Morning, Evening.');
      if (shifts.length > 6) L.fail('Use at most 6 shifts a day.');
      if (shifts.some(s => s.toLowerCase() === 'off')) L.fail('"Off" is added for you; list only working shifts.');
      unique(staff, 'staff'); unique(shifts, 'shifts');
      const perShift = whole(v.perShift, 'People needed on each shift', 1, 20);
      const week = blank(v.week) ? 1 : whole(v.week, 'Week of the rotation', 1, 520);
      const start = blank(v.start) ? L.parseDate(L.todayISO()) : L.parseDate(v.start, 'week start');
      const p = plan(staff, shifts, perShift, start, week);
      const worked = p.count.map(c => c.shifts.reduce((a, b) => a + b, 0));
      const lo = Math.min.apply(null, worked), hi = Math.max.apply(null, worked);
      const text = staff.map((s, i) => `${s}: ${worked[i]} shift(s) (` + shifts.map((sh, k) => `${sh} ${p.count[i].shifts[k]}`).join(', ') + `), ${p.count[i].off} day(s) off`).join('\n');
      const sd = p.days[0].date, ed = p.days[6].date;
      return {
        items: [
          { label: 'Week', value: `${week}: ${L.formatDate(sd)} to ${L.formatDate(ed)}` },
          { label: 'Staff', value: String(staff.length) },
          { label: 'People working each day', value: `${shifts.length * perShift} (${shifts.length} shift(s) x ${perShift})` },
          { label: 'People off each day', value: String(p.offPerDay) },
          { label: 'Shifts per person this week', value: lo === hi ? String(lo) : `${lo} to ${hi}` }
        ],
        table: { columns: ['Date', 'Day'].concat(shifts, ['Off']), rows: p.days.map(d => [L.formatDate(d.date), L.WEEKDAYS[d.date.getUTCDay()]].concat(d.byShift.map(x => x.join(', ')), [d.off.join(', ') || '-'])) },
        text,
        note: p.offPerDay === 0
          ? 'Nobody gets a day off with this many staff, and people go straight from the last shift to the first. Add staff so the rotation includes days off.'
          : 'Each person moves forward one place a day: through each shift in order, then a day off. For next week, keep the same staff order and set the week to the next number.'
      };
    }
  };
  return { meta, spec, plan };
});
