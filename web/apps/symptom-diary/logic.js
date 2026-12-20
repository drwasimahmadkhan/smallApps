(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'symptom-diary',
    name: 'Symptom Diary',
    tagline: 'Note symptoms with severity and dates',
    features: ['Log each symptom with date, time, severity from 1 to 10 and a note (trigger, medicine, food); kept in this browser only',
      'Summary per symptom: how often, on how many days, average and worst severity, first and last time', 'Worse or better: compares the first and second half of the period for each symptom',
      'Pick a period or one symptom; a dated list to show or send to your doctor', 'Daily worst severity drawn as bars']
  };

  const blank = x => String(x === undefined || x === null ? '' : x).trim() === '';

  function readTime(t, label) {
    if (blank(t)) return '';
    const m = /^(\d{1,2}):(\d{2})$/.exec(String(t).trim());
    if (!m || Number(m[1]) > 23 || Number(m[2]) > 59) L.fail(`Enter ${label} like 08:30 (or leave it empty).`);
    return `${m[1].padStart(2, '0')}:${m[2]}`;
  }

  /** Average of the first and second half of the period, by date (needs entries in both halves). */
  function trend(entries, from, to) {
    const mid = from.getTime() + (to.getTime() - from.getTime()) / 2;
    const a = entries.filter(e => e.dt.getTime() <= mid), b = entries.filter(e => e.dt.getTime() > mid);
    if (!a.length || !b.length || to.getTime() === from.getTime()) return null;
    const avg = x => L.sum(x.map(e => e.sev)) / x.length;
    return { first: avg(a), second: avg(b) };
  }

  const spec = {
    inputs: [
      { id: 'rows', label: 'Diary', type: 'rows', rowName: 'entry', wide: true, columns: [
        { id: 'date', label: 'Date', type: 'date' }, { id: 'time', label: 'Time', type: 'time' },
        { id: 'symptom', label: 'Symptom', placeholder: 'Headache' },
        { id: 'severity', label: 'Severity', type: 'select', value: '5', options: [10, 9, 8, 7, 6, 5, 4, 3, 2, 1].map(k => ({ value: String(k), label: `${k}${k === 10 ? ' – worst' : k === 1 ? ' – very mild' : ''}` })) },
        { id: 'note', label: 'Note (trigger, medicine, food)', placeholder: 'after skipping lunch' }],
        value: [
          { date: '2026-12-01', time: '09:00', symptom: 'Headache', severity: '6', note: 'slept late' },
          { date: '2026-12-03', time: '18:30', symptom: 'Headache', severity: '5', note: 'long screen time' },
          { date: '2026-12-04', time: '', symptom: 'Acidity', severity: '4', note: 'spicy dinner' },
          { date: '2026-12-08', time: '10:15', symptom: 'headache', severity: '3', note: 'took paracetamol' },
          { date: '2026-12-10', time: '22:00', symptom: 'Acidity', severity: '6', note: 'late tea' },
          { date: '2026-12-12', time: '08:00', symptom: 'Headache', severity: '2', note: '' }] },
      { id: 'from', label: 'From (empty = first entry)', type: 'date', value: '' },
      { id: 'to', label: 'To (empty = last entry)', type: 'date', value: '' },
      { id: 'only', label: 'Only this symptom (empty = all)', type: 'text', value: '' }
    ],
    compute(v) {
      const entries = [];
      (v.rows || []).forEach((r, i) => {
        const n = i + 1;
        if (blank(r.date) && blank(r.symptom) && blank(r.note)) return;
        const dt = L.parseDate(r.date, `the date on row ${n}`, { minYear: 1900, maxYear: 2200 });
        const symptom = String(r.symptom || '').trim().replace(/\s+/g, ' ').slice(0, 60);
        if (!symptom) L.fail(`Row ${n}: write which symptom it was.`);
        const sev = L.num(blank(r.severity) ? '5' : r.severity, `the severity on row ${n}`, { integer: true, min: 1, max: 10 });
        entries.push({ dt, date: L.formatDate(dt), time: readTime(r.time, `the time on row ${n}`), symptom, key: symptom.toLowerCase(), sev, note: String(r.note || '').trim().slice(0, 200), row: n });
      });
      if (!entries.length) L.fail('Add a diary entry with a date and a symptom.');
      entries.sort((a, b) => a.dt - b.dt || a.time.localeCompare(b.time) || a.row - b.row);
      const from = blank(v.from) ? entries[0].dt : L.parseDate(v.from, 'the From date', { minYear: 1900, maxYear: 2200 });
      const to = blank(v.to) ? entries[entries.length - 1].dt : L.parseDate(v.to, 'the To date', { minYear: 1900, maxYear: 2200 });
      if (to < from) L.fail('The To date must be on or after the From date.');
      const onlyKey = String(v.only || '').trim().toLowerCase().replace(/\s+/g, ' ');
      const names = new Map();
      entries.forEach(e => { if (!names.has(e.key)) names.set(e.key, e.symptom[0].toUpperCase() + e.symptom.slice(1)); });
      if (onlyKey && !names.has(onlyKey)) L.fail(`"${v.only.trim()}" is not in the diary. Symptoms logged: ${[...names.values()].join(', ')}.`);
      const sel = entries.filter(e => e.dt >= from && e.dt <= to && (!onlyKey || e.key === onlyKey));
      const span = L.daysBetween(from, to) + 1;
      const range = `${L.formatDate(from)} to ${L.formatDate(to)} (${span} day${span === 1 ? '' : 's'})`;
      if (!sel.length) return { items: [{ label: 'Entries in this period', value: '0' }, { label: 'Period', value: range }, { label: 'Tip', value: 'Widen the dates or clear the symptom filter.' }] };
      const groups = new Map();
      sel.forEach(e => { if (!groups.has(e.key)) groups.set(e.key, []); groups.get(e.key).push(e); });
      const days = list => new Set(list.map(e => e.date)).size;
      const worst = sel.reduce((m, e) => (e.sev > m.sev ? e : m));
      const rows = [...groups].map(([k, list]) => {
        const t = trend(list, from, to);
        const dir = !t ? 'not enough entries' : Math.abs(t.second - t.first) < 0.5 ? 'about the same' : t.second < t.first ? `better (${L.fmt(t.first, 1)} → ${L.fmt(t.second, 1)})` : `worse (${L.fmt(t.first, 1)} → ${L.fmt(t.second, 1)})`;
        return { name: names.get(k), list, row: [names.get(k), list.length, days(list), L.fmt(L.sum(list.map(e => e.sev)) / list.length, 1), Math.max.apply(null, list.map(e => e.sev)), list[0].date, list[list.length - 1].date, dir] };
      }).sort((a, b) => b.list.length - a.list.length || a.name.localeCompare(b.name));
      const perDay = new Map();
      sel.forEach(e => perDay.set(e.date, Math.max(perDay.get(e.date) || 0, e.sev)));
      const daysWith = perDay.size;
      const text = `Symptom diary, ${range}${onlyKey ? ', ' + names.get(onlyKey) + ' only' : ''}\n\n` +
        sel.map(e => `${e.date}${e.time ? ' ' + e.time : ''}  ${names.get(e.key)}  ${e.sev}/10${e.note ? '  – ' + e.note : ''}`).join('\n');
      const severe = sel.filter(e => e.sev >= 8);
      return {
        items: [
          { label: 'Entries in this period', value: `${sel.length} on ${daysWith} of ${span} day${span === 1 ? '' : 's'}` },
          { label: 'Most frequent', value: `${rows[0].name} (${rows[0].list.length} time${rows[0].list.length === 1 ? '' : 's'})` },
          { label: 'Worst', value: `${names.get(worst.key)} ${worst.sev}/10 on ${L.longDate(worst.dt)}${worst.time ? ' at ' + worst.time : ''}` },
          { label: 'Period', value: range }
        ],
        table: { caption: 'Per symptom', columns: ['Symptom', 'Times', 'Days', 'Average severity', 'Worst', 'First', 'Last', 'Second half of the period vs first'], rows: rows.map(r => r.row) },
        bars: [...perDay].slice(-21).map(([d, s]) => ({ label: d.slice(5), value: s, max: 10, display: `${s}/10` })),
        text,
        note: (severe.length ? `${severe.length} entr${severe.length === 1 ? 'y was' : 'ies were'} 8/10 or worse. ` : '') +
          'This diary helps you describe symptoms; it does not diagnose. See a doctor for symptoms that are severe, sudden, getting worse or worrying you, and call your emergency number (1122 in much of Pakistan) for chest pain, trouble breathing or fainting.'
      };
    }
  };
  return { meta, spec, trend };
});
