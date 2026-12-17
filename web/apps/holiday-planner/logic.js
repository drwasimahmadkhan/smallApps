(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'holiday-planner', name: 'Holiday Planner', tagline: 'Leave days to maximise holidays',
    features: ['Finds the leave days that join public holidays and weekends into the longest breaks', 'Your own holiday list (one date or a date range per line)',
      'Saturday-Sunday, Sunday-only or Friday weekends', 'Ranks breaks by days off per leave day and fits them into your leave balance', 'Shows holidays that fall on a weekend'] };

  const WEEKENDS = { satsun: ['Saturday and Sunday', [6, 0]], sun: ['Sunday only', [0]], frisat: ['Friday and Saturday', [5, 6]], fri: ['Friday only', [5]] };
  const MAX_SPAN = 1100;
  const EXAMPLE = [
    '2027-02-05 Kashmir Solidarity Day', '2027-03-10 to 2027-03-12 Eid ul Fitr (expected, moon-dependent)', '2027-03-23 Pakistan Day', '2027-05-01 Labour Day',
    '2027-05-17 to 2027-05-19 Eid ul Adha (expected, moon-dependent)', '2027-06-14 to 2027-06-15 Ashura (expected, moon-dependent)', '2027-08-14 Independence Day',
    '2027-08-15 Eid Milad un Nabi (expected, moon-dependent)', '2027-11-09 Iqbal Day', '2027-12-25 Quaid-e-Azam Day'].join('\n');
  const short = d => `${L.WEEKDAYS[d.getUTCDay()].slice(0, 3)} ${d.getUTCDate()} ${L.MONTHS[d.getUTCMonth()].slice(0, 3)}`;

  /** Lines "YYYY-MM-DD name" or "YYYY-MM-DD to YYYY-MM-DD name" -> [{ from, to, name, line }]. */
  function parseHolidays(text) {
    const out = [];
    L.lines(text).forEach((raw, i) => {
      const s = raw.trim();
      if (!s || s.startsWith('#')) return;
      const m = /^(\S+)(?:\s+(?:to|-|–)\s+(\d{4}-\d{2}-\d{2}))?\s*(.*)$/.exec(s);
      const from = L.parseDate(m[1], `holiday date on line ${i + 1}`);
      const to = m[2] ? L.parseDate(m[2], `end date on line ${i + 1}`) : from;
      if (to < from) L.fail(`Line ${i + 1}: the end date is before the start date.`);
      if (L.daysBetween(from, to) > 60) L.fail(`Line ${i + 1}: a holiday longer than 60 days looks like a typing mistake.`);
      out.push({ from, to, name: m[3].trim() || 'Holiday', line: i + 1 });
    });
    return out;
  }

  /**
   * Days from start to end with off = weekend or holiday. Candidate breaks: a run of up to `maxLeave`
   * working days taken as leave, widened over the off days on each side. Breaks are picked one at a time:
   * first those joined to a weekday public holiday, by the most extra days off per extra leave day (ties:
   * longer, then earlier); plain long weekends only when no holiday break can grow. A pick may grow a break
   * already chosen but never cut through one.
   */
  function plan(start, end, weekend, holidays, leave, maxLeave) {
    const n = L.daysBetween(start, end) + 1;
    const days = [];
    for (let i = 0; i < n; i++) {
      const date = L.addDays(start, i);
      days.push({ date, weekend: weekend.includes(date.getUTCDay()), holiday: '' });
    }
    for (const h of holidays) {
      for (let d = h.from; d <= h.to; d = L.addDays(d, 1)) {
        const i = L.daysBetween(start, d);
        if (i >= 0 && i < n && !days[i].holiday) days[i].holiday = h.name;
      }
    }
    const off = days.map(d => d.weekend || !!d.holiday);
    const cands = [];
    for (let s = 0; s < n; s++) {
      if (off[s]) continue;
      let left = s; while (left > 0 && off[left - 1]) left--;
      let cost = 0;
      for (let e = s; e < n && cost < maxLeave; e++) {
        if (off[e]) continue;
        cost++;
        let right = e; while (right + 1 < n && off[right + 1]) right++;
        cands.push({ left, right, s, e, cost, len: right - left + 1 });
      }
    }
    const holidayIn = c => { for (let i = c.left; i <= c.right; i++) if (days[i].holiday && !days[i].weekend) return true; return false; }; // a holiday on a weekend adds nothing
    for (const c of cands) c.linked = holidayIn(c);
    let chosen = [];
    let budget = leave;
    // Each round takes the candidate with the most extra days off per extra leave day. A candidate may
    // swallow breaks already chosen (that is how a break grows), but may not cut through one.
    while (budget > 0) {
      let best = null;
      for (const c of cands) {
        let cost = c.cost, gain = c.len, ok = true;
        for (const x of chosen) {
          const touch = c.left <= x.right + 1 && c.right >= x.left - 1;
          if (!touch) continue;
          if (c.left <= x.left && c.right >= x.right && !(c.left === x.left && c.right === x.right)) { cost -= x.cost; gain -= x.len; } else { ok = false; break; }
        }
        if (!ok || cost <= 0 || cost > budget) continue;
        const r = gain / cost;
        if (!best || c.linked > best.c.linked || (c.linked === best.c.linked && (r > best.r + 1e-12 || (Math.abs(r - best.r) <= 1e-12 && (c.len > best.c.len || (c.len === best.c.len && c.left < best.c.left)))))) best = { c, r, cost };
      }
      if (!best) break;
      const c = best.c;
      chosen = chosen.filter(x => !(c.left <= x.right + 1 && c.right >= x.left - 1)).concat([c]);
      budget -= best.cost;
    }
    chosen.sort((a, b) => a.left - b.left);
    return { days, off, chosen, used: leave - budget };
  }

  const spec = {
    inputs: [
      { id: 'from', label: 'Plan from', type: 'date', value: '2027-01-01' },
      { id: 'to', label: 'Plan to', type: 'date', value: '2027-12-31' },
      { id: 'weekend', label: 'Your weekend', type: 'select', value: 'satsun', options: Object.keys(WEEKENDS).map(k => ({ value: k, label: WEEKENDS[k][0] })) },
      { id: 'leave', label: 'Leave days you can take', type: 'number', value: '10' },
      { id: 'maxLeave', label: 'Most leave days in one break', type: 'number', value: '5' },
      { id: 'holidays', label: 'Public holidays (one per line: date, or date to date, then the name)', type: 'textarea', rows: 10, wide: true, value: EXAMPLE,
        help: 'Example list for Pakistan 2027. Eid, Ashura and Milad dates depend on the moon: replace them with the dates the government announces.' }
    ],
    compute(v) {
      const start = L.parseDate(v.from, 'plan-from date', { minYear: 1900, maxYear: 2200 });
      const end = L.parseDate(v.to, 'plan-to date', { minYear: 1900, maxYear: 2200 });
      if (end < start) L.fail('The plan-to date is before the plan-from date.');
      if (L.daysBetween(start, end) + 1 > MAX_SPAN) L.fail('Plan at most 3 years at a time.');
      const weekend = L.choice(WEEKENDS, v.weekend, 'weekend')[1];
      const leave = L.num(v.leave, 'Leave days', { integer: true, min: 0, max: 120 });
      const maxLeave = L.num(v.maxLeave, 'Most leave days in one break', { integer: true, min: 1, max: 30 });
      const hol = parseHolidays(v.holidays);
      const p = plan(start, end, weekend, hol, leave, maxLeave);
      const fmtD = d => L.formatDate(d);
      const totalOff = L.sum(p.chosen.map(c => c.len));
      const onWeekend = [];
      for (const d of p.days) if (d.holiday && d.weekend) onWeekend.push(`${d.holiday} (${short(d.date)})`);
      const outside = hol.filter(h => h.to < start || h.from > end).length;
      const items = [
        { label: 'Leave used', value: `${p.used} of ${leave} day${leave === 1 ? '' : 's'}`, highlight: true },
        { label: 'Days off in these breaks', value: `${totalOff} day${totalOff === 1 ? '' : 's'} in ${p.chosen.length} break${p.chosen.length === 1 ? '' : 's'}` },
        { label: 'Longest break', value: p.chosen.length ? (() => { const b = p.chosen.reduce((a, c) => (c.len > a.len ? c : a)); return `${b.len} days, ${short(p.days[b.left].date)} to ${short(p.days[b.right].date)}`; })() : 'none' },
        { label: 'Holidays on your weekend', value: onWeekend.length ? onWeekend.join('; ') : 'none' }
      ];
      if (outside) items.push({ label: 'Not counted', value: `${outside} holiday line${outside === 1 ? '' : 's'} outside the dates you are planning` });
      if (leave && !p.chosen.length) items.push({ label: 'Note', value: 'No working days to take as leave in these dates.' });
      if (p.used < leave && p.chosen.length) items.push({ label: 'Leave left over', value: `${leave - p.used} day${leave - p.used === 1 ? '' : 's'}: use them to make one of these breaks longer, or keep them` });
      return {
        items,
        table: { caption: 'Suggested breaks, in date order', columns: ['Break', 'Take leave on', 'Leave days', 'Days off in a row', 'Holidays in it'],
          rows: p.chosen.map(c => {
            const lv = [], hs = new Set();
            for (let i = c.left; i <= c.right; i++) { if (!p.off[i]) lv.push(short(p.days[i].date)); if (p.days[i].holiday) hs.add(p.days[i].holiday); }
            return [`${fmtD(p.days[c.left].date)} to ${fmtD(p.days[c.right].date)}`, lv.join(', '), c.cost, c.len, [...hs].join(', ') || 'weekend only'];
          }) },
        note: 'Leave goes first to breaks around weekday public holidays, by days off per leave day; plain long weekends come after. It is a strong plan, not always the only best one. Check your office\u2019s own holiday list and leave rules.'
      };
    }
  };
  return { meta, spec, plan, parseHolidays };
});
