(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'blood-pressure-log', name: 'Blood Pressure Log', tagline: 'Record readings and see the category',
    features: ['Log date, time, systolic, diastolic and pulse; kept in this browser only', 'Category for every reading and for your average (ACC/AHA 2017 or ESC/ESH 2018 bands)',
      'Averages over all readings or the last 7 or 30 days', 'Flags readings above 180/120 that need urgent attention'] };

  // Each band: [name, systolic from, diastolic from]. A reading takes the highest band either number reaches.
  const GUIDES = {
    acc: { name: 'ACC/AHA 2017', bands: [['Normal', 0, 0], ['Elevated', 120, Infinity], ['Stage 1 hypertension', 130, 80], ['Stage 2 hypertension', 140, 90], ['Hypertensive crisis', 181, 121]] },
    esh: { name: 'ESC/ESH 2018', bands: [['Optimal', 0, 0], ['Normal', 120, 80], ['High normal', 130, 85], ['Grade 1 hypertension', 140, 90], ['Grade 2 hypertension', 160, 100], ['Grade 3 hypertension', 180, 110]] }
  };

  /** Index of the band for one reading (the higher of the systolic and diastolic bands). */
  function band(guide, sys, dia) {
    let i = 0;
    guide.bands.forEach((b, k) => { if (sys >= b[1] || dia >= b[2]) i = k; });
    return i;
  }
  function category(guideId, sys, dia) { const g = L.choice(GUIDES, guideId, 'guideline'); return g.bands[band(g, sys, dia)][0]; }

  function parseTime(s, n) {
    const t = String(s || '').trim();
    if (!t) return 0;
    const m = /^(\d{1,2}):(\d{2})$/.exec(t);
    if (!m || +m[1] > 23 || +m[2] > 59) L.fail(`Row ${n}: enter the time like 08:30 (24-hour), or leave it blank.`);
    return +m[1] * 60 + +m[2];
  }

  function readings(rows) {
    const out = [];
    (rows || []).forEach((r, i) => {
      const n = i + 1;
      const blank = x => String(x === undefined || x === null ? '' : x).trim() === '';
      if (blank(r.sys) && blank(r.dia) && blank(r.date)) return;
      const date = L.parseDate(r.date, `the date on row ${n}`, { minYear: 1900, maxYear: 2200 });
      const sys = L.num(r.sys, `row ${n} systolic`, { integer: true, min: 60, max: 300 });
      const dia = L.num(r.dia, `row ${n} diastolic`, { integer: true, min: 30, max: 200 });
      if (dia >= sys) L.fail(`Row ${n}: the top number (systolic) must be higher than the bottom number (diastolic). Did you swap them?`);
      const pulse = blank(r.pulse) ? null : L.num(r.pulse, `row ${n} pulse`, { integer: true, min: 30, max: 250 });
      out.push({ n, date, minute: parseTime(r.time, n), time: String(r.time || '').trim(), sys, dia, pulse });
    });
    return out.sort((a, b) => a.date - b.date || a.minute - b.minute);
  }

  const spec = {
    inputs: [
      { id: 'rows', label: 'Readings', type: 'rows', rowName: 'reading', columns: [
        { id: 'date', label: 'Date', type: 'date' }, { id: 'time', label: 'Time', type: 'time' },
        { id: 'sys', label: 'Systolic (top)', type: 'number' }, { id: 'dia', label: 'Diastolic (bottom)', type: 'number' }, { id: 'pulse', label: 'Pulse', type: 'number' }],
        value: [{ date: '2026-12-01', time: '08:00', sys: '128', dia: '82', pulse: '72' }, { date: '2026-12-02', time: '08:10', sys: '135', dia: '86', pulse: '75' },
          { date: '2026-12-03', time: '20:30', sys: '122', dia: '78', pulse: '70' }] },
      { id: 'guide', label: 'Categories', type: 'select', value: 'acc', options: [{ value: 'acc', label: 'ACC/AHA 2017 (US)' }, { value: 'esh', label: 'ESC/ESH 2018 (Europe)' }] },
      { id: 'period', label: 'Average over', type: 'select', value: 'all', options: [{ value: 'all', label: 'All readings' }, { value: '7', label: 'Last 7 days of the log' }, { value: '30', label: 'Last 30 days of the log' }] }
    ],
    compute(v) {
      const g = L.choice(GUIDES, v.guide, 'guideline');
      const days = L.choice({ all: 0, 7: 7, 30: 30 }, v.period, 'period');
      const all = readings(v.rows);
      if (!all.length) L.fail('Add at least one reading with a date, systolic and diastolic number.');
      const last = all[all.length - 1].date;
      const used = days ? all.filter(r => L.daysBetween(r.date, last) < days) : all;
      const avg = a => L.sum(a) / a.length;
      const aSys = avg(used.map(r => r.sys)), aDia = avg(used.map(r => r.dia));
      const pulses = used.filter(r => r.pulse !== null).map(r => r.pulse);
      const avgCat = g.bands[band(g, Math.round(aSys), Math.round(aDia))][0];
      const high = used.reduce((m, r) => (band(g, r.sys, r.dia) > band(g, m.sys, m.dia) || (band(g, r.sys, r.dia) === band(g, m.sys, m.dia) && r.sys > m.sys) ? r : m), used[0]);
      const crisis = all.filter(r => r.sys > 180 || r.dia > 120);
      const counts = g.bands.map(b => [b[0], 0]);
      used.forEach(r => counts[band(g, r.sys, r.dia)][1]++);
      const label = r => `${r.sys}/${r.dia} on ${L.formatDate(r.date)}${r.time ? ' ' + r.time : ''}`;
      let note = `Categories follow ${g.name}. One reading does not diagnose high blood pressure: doctors look at the average of several readings on different days, ideally taken seated after 5 minutes of rest.`;
      if (crisis.length) note = `${crisis.length} reading(s) above 180/120. If you also have chest pain, breathlessness, weakness or vision changes, get emergency care now; otherwise recheck after 5 minutes and contact your doctor. ` + note;
      return {
        items: [
          { label: `Average (${used.length} reading${used.length === 1 ? '' : 's'})`, value: `${L.fmt(aSys, 0)}/${L.fmt(aDia, 0)} mmHg: ${avgCat}`, highlight: true },
          { label: 'Average pulse', value: pulses.length ? L.fmt(avg(pulses), 0) + ' bpm' : 'not recorded' },
          { label: 'Highest reading', value: label(high) + ': ' + g.bands[band(g, high.sys, high.dia)][0] },
          { label: 'Lowest systolic', value: Math.min(...used.map(r => r.sys)) + ' mmHg' },
          { label: 'Readings above 180/120', value: String(crisis.length) }
        ],
        bars: counts.filter(c => c[1] > 0).map(c => ({ label: c[0], value: c[1], display: String(c[1]) })),
        table: { caption: 'All readings', columns: ['Date', 'Time', 'BP (mmHg)', 'Pulse', 'Category'],
          rows: all.map(r => [L.formatDate(r.date), r.time || '—', r.sys + '/' + r.dia, r.pulse === null ? '—' : r.pulse, g.bands[band(g, r.sys, r.dia)][0]]) },
        note
      };
    }
  };
  return { meta, spec, category };
});
