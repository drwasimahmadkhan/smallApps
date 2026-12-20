(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'speed-distance-time', name: 'Speed Distance Time', tagline: 'Solve any of the three',
    features: ['Find speed, distance or time from the other two', 'Distance in km, metres, miles or nautical miles; speed in km/h, m/s, mph or knots',
      'Time as h:mm:ss, h:mm or decimal hours', 'Answer in every unit, plus pace per km and per mile'] };

  const DIST = { km: { label: 'km', m: 1000 }, m: { label: 'm', m: 1 }, mi: { label: 'miles', m: 1609.344 }, nmi: { label: 'nautical miles', m: 1852 } };
  const SPEED = { kmh: { label: 'km/h', ms: 1000 / 3600 }, ms: { label: 'm/s', ms: 1 }, mph: { label: 'mph', ms: 1609.344 / 3600 }, kn: { label: 'knots', ms: 1852 / 3600 } };

  /** Seconds from "1:30" (h:mm), "1:30:15" (h:mm:ss) or "1.5" (hours). */
  function parseTime(s) {
    const t = String(s === undefined || s === null ? '' : s).trim();
    if (!t) L.fail('Enter the time, like 1:30 (1 hour 30 minutes), 0:45:30 or 1.5 hours.');
    const m = /^(\d+):(\d{1,2})(?::(\d{1,2}(?:\.\d+)?))?$/.exec(t);
    if (m) {
      if (+m[2] > 59 || (m[3] !== undefined && +m[3] >= 60)) L.fail('Minutes and seconds in the time must be below 60.');
      return L.num(m[1], 'Hours', { max: 1e6 }) * 3600 + +m[2] * 60 + (m[3] === undefined ? 0 : +m[3]);
    }
    return L.num(t, 'Time (hours)', { max: 1e6 }) * 3600;
  }
  function clock(sec) {
    const r = Math.round(sec), h = Math.floor(r / 3600), m = Math.floor(r % 3600 / 60), s = r % 60;
    return `${h}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
  }
  const pace = sec => { const r = Math.round(sec); return `${Math.floor(r / 60)}:${String(r % 60).padStart(2, '0')}`; };

  /** Solve with SI values (metres, m/s, seconds); the unknown is ignored. */
  function solve(what, metres, ms, sec) {
    if (what === 'speed') return { metres, sec, ms: metres / sec };
    if (what === 'distance') return { ms, sec, metres: ms * sec };
    return { metres, ms, sec: metres / ms };
  }

  const spec = {
    inputs: [
      { id: 'what', label: 'Find', type: 'select', value: 'speed', options: [{ value: 'speed', label: 'Speed' }, { value: 'distance', label: 'Distance' }, { value: 'time', label: 'Time' }] },
      { id: 'dist', label: 'Distance', type: 'number', value: '120' },
      { id: 'distUnit', label: 'Distance unit', type: 'select', value: 'km', options: Object.keys(DIST).map(k => ({ value: k, label: DIST[k].label })) },
      { id: 'speed', label: 'Speed', type: 'number', value: '' },
      { id: 'speedUnit', label: 'Speed unit', type: 'select', value: 'kmh', options: Object.keys(SPEED).map(k => ({ value: k, label: SPEED[k].label })) },
      { id: 'time', label: 'Time (h:mm, h:mm:ss or hours)', type: 'text', value: '1:30', help: '1:30 means 1 hour 30 minutes; 0:05:30 is 5 minutes 30 seconds.' }
    ],
    compute(v) {
      const what = L.choice({ speed: 'speed', distance: 'distance', time: 'time' }, v.what, 'thing to find');
      const du = L.choice(DIST, v.distUnit, 'distance unit'), su = L.choice(SPEED, v.speedUnit, 'speed unit');
      const metres = what === 'distance' ? 0 : L.num(v.dist, 'Distance', { positive: true, max: 1e9 }) * du.m;
      const ms = what === 'speed' ? 0 : L.num(v.speed, 'Speed', { positive: true, max: 1e7 }) * su.ms;
      const sec = what === 'time' ? 0 : parseTime(v.time);
      if (what !== 'time' && sec <= 0) L.fail('Time must be greater than 0.');
      const r = solve(what, metres, ms, sec);
      if (r.ms > 3e8) L.fail('That is faster than light. Check the distance and time.');
      if (r.sec > 1e6 * 3600) L.fail('That takes more than a million hours. Check the numbers.');
      const sp = Object.keys(SPEED).map(k => [SPEED[k].label, L.fmtSmart(r.ms / SPEED[k].ms, 2)]);
      const di = Object.keys(DIST).map(k => [DIST[k].label, L.fmtSmart(r.metres / DIST[k].m, 3)]);
      const main = what === 'speed' ? { label: 'Speed', value: `${L.fmtSmart(r.ms / su.ms, 2)} ${su.label}` }
        : what === 'distance' ? { label: 'Distance', value: `${L.fmtSmart(r.metres / du.m, 3)} ${du.label}` }
          : { label: 'Time', value: `${clock(r.sec)} (h:mm:ss)` };
      return {
        items: [Object.assign(main, { highlight: true }),
          { label: 'Time in hours', value: L.fmtSmart(r.sec / 3600, 4) + ' h' },
          { label: 'Pace per km', value: pace(r.sec / (r.metres / 1000)) + ' min' },
          { label: 'Pace per mile', value: pace(r.sec / (r.metres / 1609.344)) + ' min' }],
        table: { caption: 'In other units', columns: ['Quantity', 'Unit', 'Value'],
          rows: sp.map(x => ['Speed', x[0], x[1]]).concat(di.map(x => ['Distance', x[0], x[1]])).concat([['Time', 'h:mm:ss', clock(r.sec)], ['Time', 'minutes', L.fmtSmart(r.sec / 60, 2)]]) }
      };
    }
  };
  return { meta, spec, solve, parseTime };
});
