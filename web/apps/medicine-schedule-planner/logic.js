(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'medicine-schedule-planner', name: 'Medicine Schedule Planner', tagline: 'Doses and times as a printable chart',
    features: ['Once to four times a day spread over your waking hours, or every 4, 6, 8 or 12 hours round the clock', 'Bedtime and once-a-week medicines',
      'Each medicine can run for its own number of days', 'Printable tick-box chart for every day, plus a daily time list to copy'] };

  const FREQ = {
    d1: { label: 'Once a day', perDay: 1 }, d2: { label: 'Twice a day', perDay: 2 }, d3: { label: '3 times a day', perDay: 3 }, d4: { label: '4 times a day', perDay: 4 },
    h4: { label: 'Every 4 hours', every: 4 }, h6: { label: 'Every 6 hours', every: 6 }, h8: { label: 'Every 8 hours', every: 8 }, h12: { label: 'Every 12 hours', every: 12 },
    bed: { label: 'At bedtime', bed: true }, week: { label: 'Once a week', weekly: true }
  };
  const FOOD = { any: '', before: 'before food', after: 'after food', with: 'with food', empty: 'on an empty stomach' };

  function parseTime(s, label) {
    const t = String(s || '').trim().toLowerCase().replace(/\./g, '');
    let m = /^(\d{1,2})(?::(\d{2}))?\s*(am|pm)$/.exec(t);
    if (m) {
      const h = +m[1], mi = +(m[2] || 0);
      if (h < 1 || h > 12 || mi > 59) L.fail(`${label}: "${s}" is not a real time.`);
      return (h % 12 + (m[3] === 'pm' ? 12 : 0)) * 60 + mi;
    }
    m = /^(\d{1,2}):(\d{2})$/.exec(t);
    if (!m || +m[1] > 23 || +m[2] > 59) L.fail(`Enter ${label.toLowerCase()} like 07:00 or 7:00 am.`);
    return +m[1] * 60 + +m[2];
  }
  const clock = m => { const x = ((m % 1440) + 1440) % 1440; return String(Math.floor(x / 60)).padStart(2, '0') + ':' + String(x % 60).padStart(2, '0'); };
  const r5 = m => Math.round(m / 5) * 5;

  /**
   * Minutes after waking for each dose. N times a day are spaced 24/N hours apart when that fits
   * between waking and bedtime, otherwise squeezed evenly from waking to bedtime. "Every N hours"
   * runs round the clock from waking. Bedtime doses sit at bedtime.
   */
  function offsets(freqId, awake) {
    const f = FREQ[freqId];
    if (f.bed) return [awake];
    if (f.every) return Array.from({ length: 24 / f.every }, (_, i) => i * f.every * 60);
    if (f.weekly || f.perDay === 1) return [0];
    const gap = Math.min(1440 / f.perDay, awake / (f.perDay - 1));
    return Array.from({ length: f.perDay }, (_, i) => r5(i * gap));
  }

  const spec = {
    inputs: [
      { id: 'start', label: 'First day', type: 'date', value: () => L.todayISO() },
      { id: 'days', label: 'Days to chart', type: 'number', value: '7' },
      { id: 'wake', label: 'Usual wake-up time', type: 'time', value: '07:00' },
      { id: 'bed', label: 'Usual bedtime', type: 'time', value: '22:00' },
      { id: 'meds', label: 'Medicines', type: 'rows', rowName: 'medicine', wide: true, columns: [
        { id: 'name', label: 'Medicine', placeholder: 'Panadol 500 mg' }, { id: 'dose', label: 'Dose', placeholder: '1 tablet' },
        { id: 'freq', label: 'How often', type: 'select', value: 'd1', options: Object.keys(FREQ).map(k => ({ value: k, label: FREQ[k].label })) },
        { id: 'food', label: 'Food', type: 'select', value: 'any', options: [{ value: 'any', label: 'Any time' }, { value: 'before', label: 'Before food' }, { value: 'after', label: 'After food' }, { value: 'with', label: 'With food' }, { value: 'empty', label: 'Empty stomach' }] },
        { id: 'for', label: 'For how many days (blank = all)', type: 'number' }],
        value: [{ name: 'Panadol 500 mg', dose: '1 tablet', freq: 'd3', food: 'after', for: '3' }, { name: 'Amoxicillin 500 mg', dose: '1 capsule', freq: 'h8', food: 'any', for: '' },
          { name: 'Vitamin D', dose: '1 sachet', freq: 'week', food: 'with', for: '' }] }
    ],
    compute(v) {
      const start = L.parseDate(v.start, 'First day', { minYear: 1900, maxYear: 2200 });
      const days = L.num(v.days, 'Days to chart', { integer: true, min: 1, max: 90 });
      const wake = parseTime(v.wake, 'Wake-up time'), bed = parseTime(v.bed, 'Bedtime');
      const awake = ((bed - wake) % 1440 + 1440) % 1440;
      if (awake < 6 * 60) L.fail('Bedtime should be at least 6 hours after waking. Check both times.');
      const blank = x => String(x === undefined || x === null ? '' : x).trim() === '';
      const meds = [];
      (v.meds || []).forEach((r, i) => {
        const n = i + 1;
        if (blank(r.name) && blank(r.dose)) return;
        const name = String(r.name || '').trim();
        if (!name) L.fail(`Row ${n}: enter the medicine name.`);
        const freq = r.freq || 'd1';
        L.choice(FREQ, freq, `"how often" on row ${n}`);
        const food = L.choice(FOOD, r.food || 'any', `food timing on row ${n}`);
        const forDays = blank(r.for) ? days : L.num(r.for, `the days for ${name}`, { integer: true, min: 1, max: 90 });
        if (forDays > days) L.fail(`${name} runs for ${forDays} days but the chart shows ${days}. Raise "Days to chart".`);
        meds.push({ n, name, dose: String(r.dose || '').trim(), freq, food, forDays });
      });
      if (!meds.length) L.fail('Add at least one medicine.');
      if (meds.length > 12) L.fail('Chart up to 12 medicines at a time.');
      const slots = [];
      meds.forEach(m => offsets(m.freq, awake).forEach(o => slots.push({ off: o, time: clock(wake + o), night: o > awake, m })));
      slots.sort((a, b) => a.off - b.off || a.m.n - b.m.n);
      const active = (m, day) => day < m.forDays && (!FREQ[m.freq].weekly || day % 7 === 0);
      const what = m => m.name + (m.dose ? ' – ' + m.dose : '') + (FOOD[m.food] ? ' (' + FOOD[m.food] + ')' : '');
      const rows = [];
      let total = 0;
      for (let d = 0; d < days; d++) {
        const dt = L.addDays(start, d);
        const cells = slots.map(s => active(s.m, d) ? '☐' : '');
        total += cells.filter(Boolean).length;
        rows.push([`Day ${d + 1}`, L.WEEKDAYS[dt.getUTCDay()].slice(0, 3) + ' ' + L.formatDate(dt)].concat(cells));
      }
      const firstDay = slots.filter(s => active(s.m, 0));
      const nights = [...new Set(slots.filter(s => s.night).map(s => s.time))];
      const lastDay = Math.max(...meds.map(m => FREQ[m.freq].weekly ? Math.floor((m.forDays - 1) / 7) * 7 + 1 : m.forDays)); // a weekly dose last falls on day 1, 8, 15...
      const text = ['Daily times (from ' + L.formatDate(start) + ')'].concat(slots.map(s =>
        `${s.time}${s.night ? ' (night)' : ''}  ${what(s.m)}${FREQ[s.m.freq].weekly ? ', once a week' : ''}${s.m.forDays < days ? `, days 1-${s.m.forDays}` : ''}`)).join('\n');
      return {
        items: [
          { label: 'Doses on day 1', value: firstDay.map(s => s.time + ' ' + s.m.name).join(', '), highlight: true },
          { label: 'Doses in the whole chart', value: String(total) },
          { label: 'Last dose day', value: L.longDate(L.addDays(start, lastDay - 1)) },
          { label: 'Doses while you would be asleep', value: nights.length ? nights.join(', ') + ' (set an alarm, or ask your doctor or pharmacist if the times can move)' : 'none' }
        ],
        table: { caption: 'Tick each dose when taken', columns: ['Day', 'Date'].concat(slots.map(s => `${s.time} ${s.m.name}`)), rows },
        text,
        note: 'This only arranges the times for the doses you enter. Follow the dose and duration on your prescription, and finish a course of antibiotics unless your doctor says otherwise.'
      };
    }
  };
  return { meta, spec, offsets, parseTime };
});
