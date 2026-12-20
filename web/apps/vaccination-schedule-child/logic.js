(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'vaccination-schedule-child', name: 'Vaccination Schedule (Child)', tagline: 'EPI schedule dates from date of birth',
    features: ['Due dates for every routine visit in Pakistan\'s EPI schedule: at birth, 6, 10 and 14 weeks, 9 and 15 months',
      'Which vaccines each visit gives: BCG, OPV, Hepatitis B, Pentavalent, PCV, Rotavirus, IPV, Measles-Rubella, Typhoid (TCV)',
      'Mark the visits already done: see what is due now, what is late and the next visit',
      'Your child\'s age today and the weekday of each visit',
      'Source named: Pakistan Expanded Programme on Immunization (EPI), Federal Directorate of Immunization. Always follow the EPI card and your vaccinator']
  };

  // Pakistan EPI routine schedule (Federal Directorate of Immunization), as published up to 2024.
  const VISITS = [
    { key: 'birth', age: 'At birth', days: 0, vaccines: ['BCG (tuberculosis)', 'OPV-0 (polio drops)', 'Hepatitis B birth dose'] },
    { key: 'w6', age: '6 weeks', days: 42, vaccines: ['OPV-1', 'Pentavalent-1 (diphtheria, tetanus, whooping cough, hepatitis B, Hib)', 'PCV-1 (pneumonia)', 'Rota-1 (diarrhoea)'] },
    { key: 'w10', age: '10 weeks', days: 70, vaccines: ['OPV-2', 'Pentavalent-2', 'PCV-2', 'Rota-2'] },
    { key: 'w14', age: '14 weeks', days: 98, vaccines: ['OPV-3', 'Pentavalent-3', 'PCV-3', 'IPV-1 (polio injection)'] },
    { key: 'm9', age: '9 months', months: 9, vaccines: ['MR-1 (measles, rubella)', 'TCV (typhoid)', 'IPV-2'] },
    { key: 'm15', age: '15 months', months: 15, vaccines: ['MR-2'] }
  ];
  const DONE = { none: 'None yet' };
  VISITS.forEach(v => { DONE[v.key] = `Up to the ${v.age.toLowerCase()} visit`; });
  const GRACE = 14; // days a visit shows as "due now" before it shows as late

  function dueDate(dob, visit) { return visit.months ? L.addMonths(dob, visit.months) : L.addDays(dob, visit.days); }

  function ageText(dob, today) {
    const d = L.ymdDiff(dob, today);
    const days = L.daysBetween(dob, today);
    if (days < 7 * 14) return `${Math.floor(days / 7)} week${Math.floor(days / 7) === 1 ? '' : 's'} ${days % 7} day${days % 7 === 1 ? '' : 's'}`;
    const m = d.years * 12 + d.months;
    return `${m} month${m === 1 ? '' : 's'} ${d.days} day${d.days === 1 ? '' : 's'}`;
  }

  const spec = {
    inputs: [
      { id: 'name', label: 'Child\'s name (optional)', type: 'text', value: '' },
      { id: 'dob', label: 'Date of birth', type: 'date', value: () => L.formatDate(L.addDays(L.parseDate(L.todayISO()), -50)) },
      { id: 'today', label: 'Today', type: 'date', value: () => L.todayISO() },
      { id: 'done', label: 'Visits already done (see the EPI card)', type: 'select', value: 'birth', options: Object.keys(DONE).map(k => ({ value: k, label: DONE[k] })) }
    ],
    compute(v) {
      const name = String(v.name || '').trim().slice(0, 40);
      const dob = L.parseDate(v.dob, 'date of birth', { minYear: 1900, maxYear: 2200 });
      const today = L.parseDate(v.today, 'today', { minYear: 1900, maxYear: 2200 });
      if (dob > today) L.fail('The date of birth is after today. Check both dates.');
      if (L.ymdDiff(dob, today).years >= 5) L.fail('This schedule is for children under 5. For an older child, ask a health worker about catch-up vaccines.');
      const doneKey = String(v.done === undefined ? 'none' : v.done);
      L.choice(DONE, doneKey, 'option for visits done');
      const doneUpTo = doneKey === 'none' ? -1 : VISITS.findIndex(x => x.key === doneKey);
      const rows = VISITS.map((x, i) => {
        const date = dueDate(dob, x);
        const left = L.daysBetween(today, date);
        const status = i <= doneUpTo ? 'Done' : left > 0 ? 'Upcoming' : -left <= GRACE ? 'Due now' : 'Late: go soon';
        return { x, date, left, status };
      });
      const open = rows.filter(r => r.status !== 'Done');
      const late = rows.filter(r => r.status === 'Late: go soon');
      const next = open[0];
      const who = name ? `${name}'s` : 'Next';
      let nextText;
      if (!next) nextText = 'All routine EPI visits are done.';
      else if (next.left > 0) nextText = `${next.x.age} visit on ${L.longDate(next.date)} (in ${next.left} day${next.left === 1 ? '' : 's'})`;
      else if (next.left === 0) nextText = `${next.x.age} visit is due today, ${L.longDate(next.date)}`;
      else nextText = `${next.x.age} visit was due on ${L.longDate(next.date)} (${-next.left} day${next.left === -1 ? '' : 's'} ago): go as soon as you can`;
      const doses = L.sum(VISITS.map(x => x.vaccines.length));
      const doneDoses = L.sum(rows.filter(r => r.status === 'Done').map(r => r.x.vaccines.length));
      return {
        items: [
          { label: `${who} visit`, value: nextText },
          { label: name ? `${name}'s age today` : 'Age today', value: ageText(dob, today) },
          { label: 'Vaccines at that visit', value: next ? next.x.vaccines.join(', ') : '—' },
          { label: 'Late visits', value: late.length ? late.map(r => r.x.age).join(', ') : 'none' },
          { label: 'Progress', value: `${doneDoses} of ${doses} doses (${doneUpTo + 1} of ${VISITS.length} visits)` }
        ],
        table: {
          caption: 'Pakistan EPI routine schedule' + (name ? ` for ${name}` : ''),
          columns: ['Age', 'Due date', 'Day', 'Vaccines', 'Status'],
          rows: rows.map(r => [r.x.age, L.formatDate(r.date), L.WEEKDAYS[r.date.getUTCDay()], r.x.vaccines.join(', '), r.status])
        },
        note: 'Schedule: Pakistan Expanded Programme on Immunization (EPI), Federal Directorate of Immunization, routine schedule as published up to 2024. Vaccines are free at government EPI centres. Schedules change (new vaccines are added), so always follow your child\'s EPI card and the vaccinator. If a visit was missed, go now: the vaccinator will check what can still be given and plan the rest. This app gives dates only, not medical advice.'
      };
    }
  };
  return { meta, spec, VISITS, dueDate };
});
