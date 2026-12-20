(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'calories-burned-calculator',
    name: 'Calories Burned Calculator',
    tagline: 'Calories by activity, time and weight',
    features: ['About 30 everyday activities with MET values from the Compendium of Physical Activities: walking, running, cycling, cricket, football, badminton, swimming, yoga, gym, housework',
      'Add several activities for one day; enter your own MET for anything not listed', 'Total calories and the extra calories above resting (what the activity really adds)',
      'Weekly total for the days you exercise, in kg or lb']
  };

  // MET values (approximate) from the 2011 Compendium of Physical Activities.
  const ACTIVITIES = {
    walk_slow: ['Walking, slow (about 3 km/h)', 2.8], walk: ['Walking, moderate (about 5 km/h)', 3.5], walk_brisk: ['Walking, brisk (about 5.6 km/h)', 4.3],
    walk_fast: ['Walking, very brisk (about 6.4 km/h)', 5.0], hike: ['Hiking', 6.0], stairs: ['Climbing stairs, slow', 4.0],
    jog: ['Jogging, general', 7.0], run10: ['Running, about 10 km/h', 9.8], run13: ['Running, about 13 km/h', 11.8],
    cycle_easy: ['Cycling, leisure (under 16 km/h)', 4.0], cycle: ['Cycling, moderate (19-22 km/h)', 8.0], bike_gym: ['Exercise bike, moderate', 7.0],
    swim_easy: ['Swimming, leisurely', 6.0], swim_laps: ['Swimming laps, fast', 9.8],
    cricket: ['Cricket (batting, bowling, fielding)', 4.8], football: ['Football, casual', 7.0], football_match: ['Football, competitive match', 10.0],
    badminton: ['Badminton, social', 5.5], tennis: ['Tennis', 7.3], table_tennis: ['Table tennis', 4.0], basketball: ['Basketball', 6.5], volleyball: ['Volleyball, casual', 3.0],
    yoga: ['Yoga (hatha)', 2.5], stretch: ['Stretching, mild', 2.3], weights: ['Weight lifting, moderate', 3.5], weights_hard: ['Weight lifting, vigorous', 6.0],
    circuit: ['Circuit training, vigorous', 8.0], aerobics_low: ['Aerobics, low impact', 5.0], aerobics_high: ['Aerobics, high impact', 7.3], skipping: ['Skipping rope, moderate', 11.8],
    garden: ['Gardening, general', 3.8], custom: ['Other (enter its MET)', null]
  };

  /** kcal = MET × 3.5 × kg ÷ 200 × minutes (1 MET = 3.5 ml O₂ per kg per minute; 5 kcal per litre of O₂). */
  function kcal(met, kg, minutes) { return met * 3.5 * kg / 200 * minutes; }

  const spec = {
    inputs: [
      { id: 'weight', label: 'Your weight', type: 'number', value: '70' },
      { id: 'unit', label: 'Weight in', type: 'select', value: 'kg', options: [{ value: 'kg', label: 'kg' }, { value: 'lb', label: 'pounds (lb)' }] },
      { id: 'rows', label: 'Activities', type: 'rows', rowName: 'activity', wide: true, columns: [
        { id: 'activity', label: 'Activity', type: 'select', value: 'walk_brisk', options: Object.keys(ACTIVITIES).map(k => ({ value: k, label: ACTIVITIES[k][0] + (ACTIVITIES[k][1] ? ` (MET ${ACTIVITIES[k][1]})` : '') })) },
        { id: 'minutes', label: 'Minutes', type: 'number', placeholder: '30' },
        { id: 'met', label: 'MET (only for Other)', type: 'number', placeholder: 'e.g. 5' }],
        value: [{ activity: 'walk_brisk', minutes: '30', met: '' }, { activity: 'cricket', minutes: '60', met: '' }] },
      { id: 'days', label: 'Days a week you do this', type: 'number', value: '5' }
    ],
    compute(v) {
      const unit = v.unit === undefined || v.unit === '' ? 'kg' : v.unit;
      const toKg = L.choice({ kg: 1, lb: 0.45359237 }, unit, 'weight unit');
      const w = L.num(v.weight, 'Your weight', unit === 'kg' ? { min: 20, max: 300 } : { min: 44, max: 660 });
      const kg = w * toKg;
      const days = L.num(v.days, 'Days a week', { integer: true, min: 0, max: 7 });
      const blank = x => String(x === undefined || x === null ? '' : x).trim() === '';
      const list = [];
      (v.rows || []).forEach((r, i) => {
        const n = i + 1;
        if (blank(r.minutes) && blank(r.met)) return;
        const key = blank(r.activity) ? 'walk_brisk' : r.activity;
        const [name, known] = L.choice(ACTIVITIES, key, `activity on row ${n}`);
        const minutes = L.num(r.minutes, `minutes on row ${n}`, { min: 0, max: 1440 });
        let met = known;
        if (met === null) {
          if (blank(r.met)) L.fail(`Row ${n}: enter the MET value for "Other" (for example 5 for a moderate activity).`);
          met = L.num(r.met, `the MET on row ${n}`, { min: 1, max: 25 });
        } else if (!blank(r.met)) L.fail(`Row ${n}: leave MET empty for ${name}; it is ${known}. Choose "Other" to use your own MET.`);
        list.push({ name: known === null ? `Other (MET ${L.fmtSmart(met)})` : name, met, minutes, total: kcal(met, kg, minutes), net: kcal(met - 1, kg, minutes) });
      });
      if (!list.length) L.fail('Add an activity with its minutes.');
      const minutes = L.sum(list.map(a => a.minutes));
      if (minutes > 1440) L.fail(`The activities add up to ${L.fmtSmart(minutes)} minutes, more than a whole day (1,440).`);
      const total = L.sum(list.map(a => a.total)), net = L.sum(list.map(a => a.net));
      const f0 = x => L.fmt(x, 0);
      return {
        items: [
          { label: 'Calories burned', value: `${f0(total)} kcal`, highlight: true },
          { label: 'Extra above resting', value: `${f0(net)} kcal`, },
          { label: 'Time', value: `${L.fmtSmart(minutes)} minutes` },
          { label: `Per week (${days} day${days === 1 ? '' : 's'})`, value: `${f0(total * days)} kcal, of which ${f0(net * days)} extra` },
          { label: 'Rough body-fat equivalent per week', value: `${L.fmt(net * days / 7700, 2)} kg (at about 7,700 kcal per kg)` }
        ],
        bars: list.map(a => ({ label: a.name, value: a.total, display: `${f0(a.total)} kcal` })),
        table: { caption: `For ${L.fmt(kg, 1)} kg`, columns: ['Activity', 'MET', 'Minutes', 'Calories', 'Extra above resting'],
          rows: list.map(a => [a.name, L.fmtSmart(a.met), L.fmtSmart(a.minutes), f0(a.total), f0(a.net)]) },
        note: 'Calories = MET × 3.5 × kg ÷ 200 × minutes. MET values are averages from the Compendium of Physical Activities; your own burn can differ by 10-20% with fitness, effort and body make-up. "Extra above resting" leaves out the 1 MET your body burns anyway.'
      };
    }
  };
  return { meta, spec, kcal, ACTIVITIES };
});
