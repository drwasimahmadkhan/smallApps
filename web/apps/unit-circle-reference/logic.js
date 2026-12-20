(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'unit-circle-reference',
    name: 'Unit Circle Reference',
    tagline: 'Angles with sine, cosine and tangent values',
    features: ['Type an angle in degrees, radians, or as a multiple of π like 5π/4', 'Exact values with square roots for every multiple of 15° (√3/2, (√6 − √2)/4 ...), plus decimals',
      'All six functions: sin, cos, tan and csc, sec, cot; "undefined" where they are', 'Quadrant, reference angle, the matching angle between 0° and 360°, and the point (cos, sin)',
      'The full table of the 16 standard angles to print']
  };

  // Exact values for reference angles 0-90 (step 15): sin, cos, tan, csc, sec, cot (null = undefined).
  const EXACT = {
    0: ['0', '1', '0', null, '1', null],
    15: ['(√6 − √2)/4', '(√6 + √2)/4', '2 − √3', '√6 + √2', '√6 − √2', '2 + √3'],
    30: ['1/2', '√3/2', '√3/3', '2', '2√3/3', '√3'],
    45: ['√2/2', '√2/2', '1', '√2', '√2', '1'],
    60: ['√3/2', '1/2', '√3', '2√3/3', '2', '√3/3'],
    75: ['(√6 + √2)/4', '(√6 − √2)/4', '2 + √3', '√6 − √2', '√6 + √2', '2 − √3'],
    90: ['1', '0', null, '1', null, '0']
  };
  const FN = ['sin', 'cos', 'tan', 'csc', 'sec', 'cot'];

  function gcd(a, b) { while (b) [a, b] = [b, a % b]; return a; }

  /** Read "30", "-45", "π/6", "5pi/4", "2π" or "0.5236" (with the unit) as { deg, exact } where exact is a whole-degree value when known exactly. */
  function readAngle(text, unit) {
    const s = String(text === undefined || text === null ? '' : text).trim().replace(/\s+/g, '').replace(/pi/gi, 'π').replace(/−/g, '-');
    if (!s) L.fail('Type an angle, like 30, 135 or 5π/4.');
    if (s.includes('π')) {
      const m = /^([+-]?)(\d+(?:\.\d+)?)?\*?π(?:\/(\d+(?:\.\d+)?))?$/.exec(s);
      if (!m) L.fail(`"${text}" is not understood. Write multiples of π like π/6, 3π/4, -2π/3 or 2π.`);
      const coef = (m[1] === '-' ? -1 : 1) * (m[2] === undefined ? 1 : Number(m[2]));
      const den = m[3] === undefined ? 1 : Number(m[3]);
      if (den === 0) L.fail('Cannot divide by zero in the angle.');
      const deg = coef * 180 / den;
      if (Math.abs(deg) > 1e6) L.fail('The angle is too large (at most 1,000,000°).');
      return { deg, fromPi: true };
    }
    const u = L.choice({ deg: 1, rad: 1 }, unit, 'angle unit');
    const x = L.num(s, 'the angle', {});
    const deg = unit === 'deg' ? x : x * 180 / Math.PI;
    if (Math.abs(deg) > 1e6) L.fail('The angle is too large (at most 1,000,000° or about 17,453 radians).');
    return { deg, fromPi: false, u };
  }

  /** Angle in radians as a multiple of π when the degrees are a whole number (30 -> π/6). */
  function piText(deg) {
    if (!Number.isInteger(deg)) return null;
    if (deg === 0) return '0';
    const g = gcd(Math.abs(deg), 180);
    const p = deg / g, q = 180 / g;
    const num = p === 1 ? 'π' : p === -1 ? '−π' : `${p < 0 ? '−' : ''}${Math.abs(p)}π`;
    return q === 1 ? num : `${num}/${q}`;
  }

  function evaluate(deg) {
    let t = ((deg % 360) + 360) % 360;
    if (Math.abs(t - 360) < 1e-9 || Math.abs(t) < 1e-9) t = 0;
    const near = Math.round(t);
    const whole = Math.abs(t - near) < 1e-9 ? near % 360 : null;
    const axis = whole !== null && whole % 90 === 0;
    const quadrant = axis ? null : t < 90 ? 1 : t < 180 ? 2 : t < 270 ? 3 : 4;
    const ref = axis ? whole % 180 === 0 ? 0 : 90 : quadrant === 1 ? t : quadrant === 2 ? 180 - t : quadrant === 3 ? t - 180 : 360 - t;
    let sin, cos;
    if (axis) { const q = whole / 90; sin = [0, 1, 0, -1][q]; cos = [1, 0, -1, 0][q]; } else { sin = Math.sin(t * Math.PI / 180); cos = Math.cos(t * Math.PI / 180); }
    const vals = [sin, cos, cos === 0 ? null : sin / cos, sin === 0 ? null : 1 / sin, cos === 0 ? null : 1 / cos, sin === 0 ? null : cos / sin];
    let exact = null;
    const refWhole = Math.abs(ref - Math.round(ref)) < 1e-9 ? Math.round(ref) : null;
    if (whole !== null && refWhole !== null && L.hasOwn(EXACT, refWhole)) {
      exact = EXACT[refWhole].map((e, i) => (e === null || vals[i] === null ? null : e === '0' ? '0' : (vals[i] < 0 ? '−' : '') + e));
    }
    return { t: whole !== null ? whole : t, quadrant, ref, vals, exact, whole };
  }

  /** Decimal with a true minus sign (−), matching the exact forms; "undefined" where the function is. */
  function fmt(x, dp) { return x === null ? 'undefined' : L.fmtSmart(L.round(x, dp) === 0 ? 0 : x, dp).replace(/^-/, '−'); }
  const where = e => (e.quadrant ? `Quadrant ${['I', 'II', 'III', 'IV'][e.quadrant - 1]}` : `On an axis (${{ 0: 'positive x', 90: 'positive y', 180: 'negative x', 270: 'negative y' }[e.t]})`);
  const show = (e, i, dp) => (e.exact ? (e.exact[i] === null ? 'undefined' : `${e.exact[i]}${/√/.test(e.exact[i]) ? ' ≈ ' + fmt(e.vals[i], dp) : ''}`) : fmt(e.vals[i], dp));

  function standardTable() {
    const angles = [0, 30, 45, 60, 90, 120, 135, 150, 180, 210, 225, 240, 270, 300, 315, 330];
    const head = 'Angle   Radians   sin       cos       tan';
    return head + '\n' + angles.map(a => {
      const e = evaluate(a);
      const c = i => (e.exact[i] === null ? 'undef.' : e.exact[i]);
      return `${(a + '°').padEnd(8)}${piText(a).padEnd(10)}${c(0).padEnd(10)}${c(1).padEnd(10)}${c(2)}`;
    }).join('\n');
  }

  const spec = {
    inputs: [
      { id: 'angle', label: 'Angle', type: 'text', value: '210', help: 'Like 30, -45, 405, π/6 or 5π/4.' },
      { id: 'unit', label: 'Number is in', type: 'select', value: 'deg', options: [{ value: 'deg', label: 'Degrees' }, { value: 'rad', label: 'Radians' }], help: 'Ignored when you write π.' },
      { id: 'dp', label: 'Decimal places', type: 'number', value: '4' }
    ],
    compute(v) {
      const dp = L.num(v.dp, 'Decimal places', { integer: true, min: 0, max: 12 });
      const unit = v.unit === undefined || v.unit === '' ? 'deg' : v.unit;
      const a = readAngle(v.angle, unit);
      const e = evaluate(a.deg);
      const degText = L.fmtSmart(a.deg, 6).replace(/^-/, '−') + '°';
      const radText = Number.isInteger(Math.round(a.deg * 1e9) / 1e9) ? `${piText(Math.round(a.deg))} ≈ ${fmt(a.deg * Math.PI / 180, dp)}` : fmt(a.deg * Math.PI / 180, Math.max(dp, 4));
      const items = [
        { label: 'Angle', value: `${degText} = ${radText} rad` },
        { label: 'Same as (0° to 360°)', value: L.fmtSmart(e.t, 6) + '°' },
        { label: 'Position', value: where(e) + (e.quadrant ? `, reference angle ${L.fmtSmart(e.ref, 6)}°` : '') },
        { label: 'sin', value: show(e, 0, dp) },
        { label: 'cos', value: show(e, 1, dp) },
        { label: 'tan', value: show(e, 2, dp) },
        { label: 'Point on the circle (cos, sin)', value: `(${e.exact ? e.exact[1] : fmt(e.vals[1], dp)}, ${e.exact ? e.exact[0] : fmt(e.vals[0], dp)})` }
      ];
      return {
        items,
        table: { caption: 'All six functions', columns: ['Function', 'Exact', 'Decimal'],
          rows: FN.map((f, i) => [f, e.exact ? (e.exact[i] === null ? 'undefined' : e.exact[i]) : '—', fmt(e.vals[i], dp)]) },
        text: 'The 16 standard angles\n' + standardTable(),
        note: (e.exact ? '' : 'Exact square-root forms exist for multiples of 15°; this angle is shown in decimals. ') +
          (!a.fromPi && unit === 'rad' ? 'A decimal number of radians is never exactly a standard angle, so values are decimals. ' : '') +
          'Signs by quadrant: all positive in I, only sin (and csc) in II, only tan (and cot) in III, only cos (and sec) in IV.'
      };
    }
  };
  return { meta, spec, readAngle, evaluate, piText };
});
