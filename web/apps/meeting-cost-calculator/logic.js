(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'meeting-cost-calculator',
    name: 'Meeting Cost Calculator',
    tagline: 'Live cost of a meeting from attendees and rates',
    features: ['Groups of attendees paid by the hour, month or year', 'Cost per minute and per hour, and the cost of the whole meeting',
      'Live running cost that ticks every second from the time the meeting started',
      'Running cost at each 5, 15, 30 and 60-minute mark', 'Monthly and yearly cost of a meeting that repeats']
  };

  // L.num also reads 0x/0b forms; only plain decimal numbers are accepted here.
  function num(value, label, opts) {
    const s = String(value === undefined || value === null ? '' : value).trim().replace(/,/g, '');
    if (s !== '' && !/^[+-]?(\d+\.?\d*|\.\d+)(e[+-]?\d+)?$/i.test(s)) L.fail(`Enter a valid number for ${label}.`);
    return L.num(value, label, opts);
  }

  /** Hourly cost of one person. */
  function hourly(pay, per, hoursPerMonth) {
    if (per === 'hour') return pay;
    if (per === 'month') return pay / hoursPerMonth;
    if (per === 'year') return pay / 12 / hoursPerMonth;
    return L.fail('Choose hour, month or year for the pay.');
  }

  /** Seconds since `startMin` (minutes after midnight) at `nowSec` (seconds after midnight); a start up to 12 hours "ahead" is taken as yesterday. */
  function elapsedSeconds(startMin, nowSec) {
    let e = nowSec - startMin * 60;
    if (e < 0 && -e > 12 * 3600) e += 86400;
    if (e < 0) L.fail('The start time is later than the time now. Check the start time, or clear it.');
    return e;
  }
  function clockNow() { const d = new Date(); return d.getHours() * 3600 + d.getMinutes() * 60 + d.getSeconds(); }
  let tick = null;
  function scheduleTick() {
    if (typeof window === 'undefined' || !window.SmallRuntime || typeof setTimeout !== 'function') return;
    clearTimeout(tick);
    tick = setTimeout(() => window.SmallRuntime.run(), 1000 - (Date.now() % 1000) + 5);
  }
  const mmss = sec => { const s = Math.floor(sec); return (s >= 3600 ? Math.floor(s / 3600) + ':' + String(Math.floor(s % 3600 / 60)).padStart(2, '0') : String(Math.floor(s / 60))) + ':' + String(s % 60).padStart(2, '0'); };

  const spec = {
    inputs: [
      { id: 'people', label: 'Who is in the meeting', type: 'rows', rowName: 'group', columns: [
        { id: 'role', label: 'Role', placeholder: 'Developer' },
        { id: 'count', label: 'People', type: 'number', value: '1' },
        { id: 'pay', label: 'Pay each', type: 'number' },
        { id: 'per', label: 'Pay is per', type: 'select', value: 'month', options: [{ value: 'hour', label: 'Hour' }, { value: 'month', label: 'Month' }, { value: 'year', label: 'Year' }] }],
        value: [
          { role: 'Developer', count: '3', pay: '2,000', per: 'hour' },
          { role: 'Manager', count: '1', pay: '880,000', per: 'month' }
        ] },
      { id: 'minutes', label: 'Meeting length (minutes)', type: 'number', value: '45' },
      { id: 'hours', label: 'Paid hours in a month', type: 'number', value: '176', help: 'Example: 22 working days × 8 hours. Used to turn monthly or yearly pay into an hourly cost.' },
      { id: 'overhead', label: 'Extra employer cost (% on top of pay)', type: 'number', value: '0', help: 'Benefits, office and equipment. 0 to count pay only.' },
      { id: 'repeats', label: 'Times this meeting happens each month', type: 'number', value: '4' },
      { id: 'started', label: 'Meeting started at (optional, for a live running cost)', type: 'time', value: '', help: 'Fill in when the meeting starts and leave the page open: the cost so far ticks up every second.' }
    ],
    compute(v) {
      const minutes = num(v.minutes, 'Meeting length', { positive: true, max: 1440 });
      const hpm = num(v.hours, 'Paid hours in a month', { min: 1, max: 744 });
      const overhead = String(v.overhead === undefined ? '' : v.overhead).trim() === '' ? 0 : num(v.overhead, 'Extra employer cost', { min: 0, max: 500 });
      const repeats = String(v.repeats === undefined ? '' : v.repeats).trim() === '' ? 1 : num(v.repeats, 'Times each month', { min: 0, max: 744 });
      const groups = (v.people || []).filter(g => String(g.pay === undefined ? '' : g.pay).trim() !== '' || String(g.role || '').trim() !== '').map((g, i) => {
        const role = String(g.role || '').trim() || `Group ${i + 1}`;
        const count = String(g.count === undefined ? '' : g.count).trim() === '' ? 1 : num(g.count, `${role} people`, { integer: true, min: 0, max: 100000 });
        const pay = num(g.pay, `${role} pay`, { min: 0, max: 1e10 });
        const each = hourly(pay, g.per || 'month', hpm) * (1 + overhead / 100);
        return { role, count, each, perHour: each * count };
      });
      if (!groups.length) L.fail('Add at least one person with their pay.');
      const people = L.sum(groups.map(g => g.count));
      if (!people) L.fail('Add at least one person to the meeting.');
      const perHour = L.sum(groups.map(g => g.perHour)), perMin = perHour / 60, total = perMin * minutes;
      const marks = [5, 15, 30, 60].filter(m => m < minutes).concat([minutes]);
      const startText = String(v.started === undefined || v.started === null ? '' : v.started).trim();
      let live = [];
      if (startText) {
        const m = /^(\d{1,2}):(\d{2})$/.exec(startText);
        if (!m || Number(m[1]) > 23 || Number(m[2]) > 59) L.fail('Enter the start time like 14:30.');
        const e = elapsedSeconds(Number(m[1]) * 60 + Number(m[2]), v.nowSeconds === undefined ? clockNow() : v.nowSeconds);
        live = [{ label: `Cost so far (${mmss(e)} elapsed)`, value: L.fmt(perMin * e / 60), highlight: true }];
        if (v.nowSeconds === undefined) scheduleTick();
      } else if (tick !== null) { clearTimeout(tick); tick = null; }
      return {
        items: live.concat([
          { label: `Cost of this ${L.fmtSmart(minutes, 2)}-minute meeting`, value: L.fmt(total) },
          { label: 'Cost per minute', value: L.fmt(perMin) },
          { label: 'Cost per hour', value: L.fmt(perHour) },
          { label: 'People', value: String(people) },
          { label: 'People-hours used', value: L.fmtSmart(people * minutes / 60, 2) },
          { label: `Each month (${L.fmtSmart(repeats, 2)} time${repeats === 1 ? '' : 's'})`, value: L.fmt(total * repeats) },
          { label: 'Each year', value: L.fmt(total * repeats * 12) }
        ]),
        table: { caption: 'Cost by group', columns: ['Group', 'People', 'Cost per person-hour', 'Cost of this meeting'],
          rows: groups.map(g => [g.role, g.count, L.fmt(g.each), L.fmt(g.perHour * minutes / 60)]) },
        bars: marks.map(m => ({ label: `After ${L.fmtSmart(m, 2)} min`, value: perMin * m, display: L.fmt(perMin * m, 0) })),
        note: startText ? 'The cost so far ticks every second while this page is open, using this device\'s clock.' : 'Fill in "Meeting started at" for a live running cost. Every extra minute adds the cost per minute shown.'
      };
    }
  };
  return { meta, spec, hourly, elapsedSeconds };
});
