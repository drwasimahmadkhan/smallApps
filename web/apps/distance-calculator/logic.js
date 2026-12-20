(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'distance-calculator', name: 'Distance Calculator', tagline: 'Distance between coordinates',
    features: ['Straight-line distance on the WGS-84 ellipsoid (Vincenty) and on a sphere (haversine)', 'Any number of points: each leg and the route total',
      'Decimal degrees, degrees-minutes-seconds and N/S/E/W letters', 'Paste "lat, lon" from a map app into one box', 'Starting compass bearing for each leg'] };

  const R = 6371.0088; // mean Earth radius in km (IUGG)
  const A = 6378137, F = 1 / 298.257223563, B = A * (1 - F); // WGS-84 in metres
  const UNITS = { km: ['km', 1], mi: ['miles', 1.609344], nmi: ['nautical miles', 1.852] };
  const rad = d => d * Math.PI / 180, deg = r => r * 180 / Math.PI;
  const POINTS = ['N', 'NNE', 'NE', 'ENE', 'E', 'ESE', 'SE', 'SSE', 'S', 'SSW', 'SW', 'WSW', 'W', 'WNW', 'NW', 'NNW'];

  /** "31.5204", "-74.35", "31°31'13\"N", "31 31 13.4 N", "S 33 52.1" -> decimal degrees. */
  function parseCoord(text, kind, label) {
    let s = String(text === undefined || text === null ? '' : text).trim();
    if (!s) L.fail(`Enter the ${label}.`);
    let hemi = '';
    const lead = /^([NSEW])\s*([\d.+-].*)$/i.exec(s), trail = /^(.*[\d°º'′"″])\s*([NSEW])$/i.exec(s);
    if (lead || trail) {
      hemi = (lead ? lead[1] : trail[2]).toUpperCase();
      s = (lead ? lead[2] : trail[1]).trim();
      if ((kind === 'lat') !== (hemi === 'N' || hemi === 'S')) L.fail(`${L.sentence(label)}: use ${kind === 'lat' ? 'N or S' : 'E or W'} for a ${kind === 'lat' ? 'latitude' : 'longitude'}.`);
    }
    let sign = 1;
    if (/^[+-]/.test(s)) { if (s[0] === '-') sign = -1; s = s.slice(1).trim(); if (hemi) L.fail(`${L.sentence(label)}: use either a minus sign or a letter (${kind === 'lat' ? 'N/S' : 'E/W'}), not both.`); }
    const parts = s.replace(/[°º'′"″:]/g, ' ').trim().split(/\s+/).filter(Boolean);
    if (!parts.length || parts.length > 3 || parts.some(p => !/^\d+(?:\.\d+)?$/.test(p))) L.fail(`${L.sentence(label)}: "${text}" is not a coordinate. Use decimal degrees like 31.5204 or degrees, minutes, seconds like 31° 31' 13" N.`);
    const [d, m, sec] = parts.map(p => L.num(p, label));
    if (parts.length > 1 && !Number.isInteger(d)) L.fail(`${L.sentence(label)}: when you give minutes, the degrees must be a whole number.`);
    if (parts.length > 2 && !Number.isInteger(m)) L.fail(`${L.sentence(label)}: when you give seconds, the minutes must be a whole number.`);
    if ((m || 0) >= 60 || (sec || 0) >= 60) L.fail(`${L.sentence(label)}: minutes and seconds must be below 60.`);
    let val = d + (m || 0) / 60 + (sec || 0) / 3600;
    if (hemi === 'S' || hemi === 'W') sign = -1;
    val *= sign;
    const max = kind === 'lat' ? 90 : 180;
    if (Math.abs(val) > max) L.fail(`${L.sentence(label)} must be between -${max} and ${max} degrees.`);
    return val === 0 ? 0 : val;
  }

  /** Great-circle distance (km) on a sphere of radius R. */
  function haversine(lat1, lon1, lat2, lon2) {
    const a = Math.sin(rad(lat2 - lat1) / 2) ** 2 + Math.cos(rad(lat1)) * Math.cos(rad(lat2)) * Math.sin(rad(lon2 - lon1) / 2) ** 2;
    return 2 * R * Math.asin(Math.min(1, Math.sqrt(a)));
  }

  /** Initial bearing in degrees 0..360 from point 1 to point 2 (sphere). */
  function bearing(lat1, lon1, lat2, lon2) {
    const y = Math.sin(rad(lon2 - lon1)) * Math.cos(rad(lat2));
    const x = Math.cos(rad(lat1)) * Math.sin(rad(lat2)) - Math.sin(rad(lat1)) * Math.cos(rad(lat2)) * Math.cos(rad(lon2 - lon1));
    return (deg(Math.atan2(y, x)) + 360) % 360;
  }

  /** Vincenty inverse on WGS-84: { km, bearing } or null when it does not converge (nearly opposite points). */
  function vincenty(lat1, lon1, lat2, lon2) {
    const Lr = rad(lon2 - lon1);
    const U1 = Math.atan((1 - F) * Math.tan(rad(lat1))), U2 = Math.atan((1 - F) * Math.tan(rad(lat2)));
    const sU1 = Math.sin(U1), cU1 = Math.cos(U1), sU2 = Math.sin(U2), cU2 = Math.cos(U2);
    let lam = Lr, iter = 0, sinS, cosS, sig, cos2a, cos2sm, sinL, cosL;
    do {
      sinL = Math.sin(lam); cosL = Math.cos(lam);
      sinS = Math.sqrt((cU2 * sinL) ** 2 + (cU1 * sU2 - sU1 * cU2 * cosL) ** 2);
      if (sinS === 0) return { km: 0, bearing: 0 };
      cosS = sU1 * sU2 + cU1 * cU2 * cosL;
      sig = Math.atan2(sinS, cosS);
      const sinA = cU1 * cU2 * sinL / sinS;
      cos2a = 1 - sinA * sinA;
      cos2sm = cos2a !== 0 ? cosS - 2 * sU1 * sU2 / cos2a : 0;
      const C = F / 16 * cos2a * (4 + F * (4 - 3 * cos2a));
      const prev = lam;
      lam = Lr + (1 - C) * F * sinA * (sig + C * sinS * (cos2sm + C * cosS * (-1 + 2 * cos2sm * cos2sm)));
      if (Math.abs(lam - prev) < 1e-12) break;
    } while (++iter < 200);
    if (iter >= 200 || Math.abs(lam) > Math.PI) return null;
    const u2 = cos2a * (A * A - B * B) / (B * B);
    const Ak = 1 + u2 / 16384 * (4096 + u2 * (-768 + u2 * (320 - 175 * u2)));
    const Bk = u2 / 1024 * (256 + u2 * (-128 + u2 * (74 - 47 * u2)));
    const dS = Bk * sinS * (cos2sm + Bk / 4 * (cosS * (-1 + 2 * cos2sm * cos2sm) - Bk / 6 * cos2sm * (-3 + 4 * sinS * sinS) * (-3 + 4 * cos2sm * cos2sm)));
    const brg = (deg(Math.atan2(cU2 * Math.sin(lam), cU1 * sU2 - sU1 * cU2 * Math.cos(lam))) + 360) % 360;
    return { km: B * Ak * (sig - dS) / 1000, bearing: brg };
  }

  const compass = b => POINTS[Math.round(b / 22.5) % 16];
  function leg(p, q) {
    const h = haversine(p.lat, p.lon, q.lat, q.lon);
    // Vincenty's method can settle on a wrong answer for nearly opposite points (over 179° apart), so the sphere is used there.
    const v = h < R * Math.PI * 179 / 180 ? vincenty(p.lat, p.lon, q.lat, q.lon) : null;
    return { from: p.name, to: q.name, sphere: h, km: v ? v.km : h, exact: !!v, bearing: v ? v.bearing : bearing(p.lat, p.lon, q.lat, q.lon) };
  }

  const spec = {
    inputs: [
      { id: 'points', label: 'Points in order', type: 'rows', rowName: 'point', columns: [
        { id: 'name', label: 'Name', placeholder: 'Lahore' }, { id: 'lat', label: 'Latitude (or "lat, lon")', placeholder: '31.5204' }, { id: 'lon', label: 'Longitude', placeholder: '74.3587' }],
        value: [{ name: 'Lahore', lat: '31.5204', lon: '74.3587' }, { name: 'Islamabad', lat: '33.6844', lon: '73.0479' }, { name: 'Peshawar', lat: '34.0151', lon: '71.5249' }] },
      { id: 'unit', label: 'Show distances in', type: 'select', value: 'km', options: Object.keys(UNITS).map(k => ({ value: k, label: UNITS[k][0] })) },
      { id: 'dp', label: 'Decimal places', type: 'number', value: '2' }
    ],
    compute(v) {
      const [unitName, perUnit] = L.choice(UNITS, v.unit, 'unit');
      const dp = L.num(v.dp, 'Decimal places', { integer: true, min: 0, max: 6 });
      const rows = (v.points || []).filter(r => String(r.name || '').trim() || String(r.lat || '').trim() || String(r.lon || '').trim());
      if (rows.length < 2) L.fail('Enter at least two points.');
      if (rows.length > 100) L.fail('Use at most 100 points.');
      const pts = rows.map((r, i) => {
        const name = String(r.name || '').trim() || `Point ${i + 1}`;
        let lat = String(r.lat === undefined ? '' : r.lat).trim(), lon = String(r.lon === undefined ? '' : r.lon).trim();
        if (!lon && /,/.test(lat)) {
          const two = lat.split(',');
          if (two.length !== 2) L.fail(`${name}: paste the position as "latitude, longitude", like 31.5204, 74.3587.`);
          [lat, lon] = two.map(s => s.trim());
        }
        return { name, lat: parseCoord(lat, 'lat', `latitude of ${name}`), lon: parseCoord(lon, 'lon', `longitude of ${name}`) };
      });
      const legs = [];
      for (let i = 1; i < pts.length; i++) legs.push(leg(pts[i - 1], pts[i]));
      const show = km => `${L.fmt(km / perUnit, dp)} ${unitName}`;
      const total = L.sum(legs.map(l => l.km));
      const direct = leg(pts[0], pts[pts.length - 1]);
      const approx = legs.concat([direct]).some(l => !l.exact);
      return {
        items: [
          { label: legs.length > 1 ? 'Route total' : 'Distance', value: show(total) },
          { label: `Straight line ${pts[0].name} to ${pts[pts.length - 1].name}`, value: show(direct.km) },
          { label: 'Starting bearing', value: `${L.fmt(legs[0].bearing, 1)}° (${compass(legs[0].bearing)}) from ${pts[0].name}` },
          { label: 'On a sphere (haversine)', value: show(L.sum(legs.map(l => l.sphere))) }
        ],
        table: { caption: 'Each leg', columns: ['From', 'To', `Distance (${unitName})`, `Sphere (${unitName})`, 'Bearing'],
          rows: legs.map(l => [l.from, l.to, L.fmt(l.km / perUnit, dp), L.fmt(l.sphere / perUnit, dp), `${L.fmt(l.bearing, 1)}° ${compass(l.bearing)}`]) },
        note: 'Straight-line ("as the crow flies") distance over the Earth\u2019s surface, not road distance; roads are usually 20 to 40% longer.' +
          (approx ? ' For points on nearly opposite sides of the Earth the ellipsoid formula does not settle, so the sphere value is shown there.' : '')
      };
    }
  };
  return { meta, spec, parseCoord, haversine, vincenty, bearing };
});
