(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'pace-calculator', name: 'Pace Calculator', tagline: 'Running pace, time and distance',
    features: ['Find pace, finish time or distance from the other two', 'Per km and per mile', 'Race predictions for 5K to marathon', 'Speed in km/h and mph'] };
  function parseTime(s, label) {
    const t = String(s || '').trim();
    if (!/^\d+(:\d{1,2}){0,2}(\.\d+)?$/.test(t)) L.fail(`Enter ${label} as h:mm:ss, mm:ss or minutes.`);
    const p = t.split(':').map(Number);
    const sec = p.length === 3 ? p[0] * 3600 + p[1] * 60 + p[2] : p.length === 2 ? p[0] * 60 + p[1] : p[0] * 60;
    if (p.slice(1).some(x => x >= 60)) L.fail(`Minutes and seconds in ${label} must be below 60.`);
    if (sec <= 0) L.fail(`${label} must be more than zero.`);
    return sec;
  }
  function hms(sec) { sec = Math.round(sec); const h = Math.floor(sec / 3600), m = Math.floor(sec % 3600 / 60), s = sec % 60; return (h ? h + ':' + String(m).padStart(2, '0') : m) + ':' + String(s).padStart(2, '0'); }
  const KM_PER_MI = 1.609344;
  const spec = {
    inputs: [
      { id: 'find', label: 'Find', type: 'select', value: 'pace', options: [{ value: 'pace', label: 'Pace (from distance and time)' }, { value: 'time', label: 'Time (from distance and pace)' }, { value: 'dist', label: 'Distance (from time and pace)' }] },
      { id: 'dist', label: 'Distance', type: 'number', value: '10' },
      { id: 'unit', label: 'Distance unit', type: 'select', value: 'km', options: [{ value: 'km', label: 'Kilometres' }, { value: 'mi', label: 'Miles' }] },
      { id: 'time', label: 'Time (h:mm:ss)', type: 'text', value: '55:00' },
      { id: 'pace', label: 'Pace per km or mile (mm:ss)', type: 'text', value: '5:30' }
    ],
    compute(v) {
      if (!['pace', 'time', 'dist'].includes(v.find)) L.fail('Choose what to find.');
      if (v.unit !== 'km' && v.unit !== 'mi') L.fail('Choose kilometres or miles.');
      const k = v.unit === 'mi' ? KM_PER_MI : 1;
      let km, sec;
      if (v.find === 'dist') { sec = parseTime(v.time, 'time'); km = sec / (parseTime(v.pace, 'pace') / k); }
      else {
        km = L.num(v.dist, 'Distance', { positive: true, max: 10000 }) * k;
        sec = v.find === 'time' ? km * parseTime(v.pace, 'pace') / k : parseTime(v.time, 'time');
      }
      const perKm = sec / km;
      if (km > 100000 || sec > 1e8) L.fail('That is far beyond any race; check the numbers.');
      const pred = [['5K', 5], ['10K', 10], ['Half marathon', 21.0975], ['Marathon', 42.195]].map(([n, d]) => [n, hms(sec * Math.pow(d / km, 1.06))]);
      return { items: [{ label: 'Pace per km', value: hms(perKm) }, { label: 'Pace per mile', value: hms(perKm * KM_PER_MI) },
        { label: 'Time', value: hms(sec) }, { label: 'Distance', value: L.fmt(km, 2) + ' km (' + L.fmt(km / KM_PER_MI, 2) + ' mi)' }, { label: 'Speed', value: L.fmt(km / sec * 3600, 2) + ' km/h (' + L.fmt(km / KM_PER_MI / sec * 3600, 2) + ' mph)' }],
        table: { caption: 'Race predictions (Riegel formula)', columns: ['Race', 'Predicted time'], rows: pred },
        note: km < 3 ? 'Predictions from a run shorter than 3 km are very rough: a short burst does not show your endurance. Use a 5K or longer result.'
          : 'Predictions assume you train for the longer distance; most people run marathons slower than this.' };
    }
  };
  return { meta, spec, parseTime, hms };
});
