(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'geometry-calculator', name: 'Geometry Calculator', tagline: 'Area and perimeter of common shapes',
    features: ['Square, rectangle, triangle (3 sides or base and height), circle, semicircle', 'Parallelogram, trapezium, rhombus, ellipse and any regular polygon', 'Shows the formula used', 'Area also in square metres and square feet'] };

  const UNITS = { mm: 0.001, cm: 0.01, m: 1, km: 1000, in: 0.0254, ft: 0.3048, yd: 0.9144 };
  const PI = Math.PI;

  /** Each shape lists the fields it uses and returns area, perimeter (null if it cannot be known) and extras. */
  const SHAPES = {
    square: { label: 'Square (side a)', needs: ['a'], calc: d => ({ area: d.a * d.a, perimeter: 4 * d.a, extra: [['Diagonal', d.a * Math.SQRT2]], formula: 'Area = a², perimeter = 4a' }) },
    rectangle: { label: 'Rectangle (length a, width b)', needs: ['a', 'b'], calc: d => ({ area: d.a * d.b, perimeter: 2 * (d.a + d.b), extra: [['Diagonal', Math.hypot(d.a, d.b)]], formula: 'Area = a × b, perimeter = 2(a + b)' }) },
    triangle3: { label: 'Triangle (three sides a, b, c)', needs: ['a', 'b', 'c'], calc: d => {
      const [x, y, z] = [d.a, d.b, d.c].sort((p, q) => p - q);
      if (x + y <= z * (1 + 1e-12)) L.fail('Those three sides cannot make a triangle: the two shorter sides must add up to more than the longest.');
      const s = (d.a + d.b + d.c) / 2;
      // Heron's formula in the numerically stable form (Kahan), sides sorted largest first.
      const area = 0.25 * Math.sqrt((z + (y + x)) * (x - (z - y)) * (x + (z - y)) * (z + (y - x)));
      const ang = (p, q, r) => Math.acos(Math.min(1, Math.max(-1, (q * q + r * r - p * p) / (2 * q * r)))) * 180 / PI;
      return { area, perimeter: 2 * s, extra: [['Height on side a', 2 * area / d.a], ['Angles (opposite a, b, c)', [ang(d.a, d.b, d.c), ang(d.b, d.a, d.c), ang(d.c, d.a, d.b)].map(t => L.fmt(t, 2) + '°').join(', ')]], formula: "Heron's formula: s = (a + b + c) / 2, area = √(s(s − a)(s − b)(s − c))" };
    } },
    triangleBH: { label: 'Triangle (base a, height h)', needs: ['a', 'h'], calc: d => ({ area: d.a * d.h / 2, perimeter: null, extra: [], formula: 'Area = ½ × a × h (the perimeter needs all three sides)' }) },
    circle: { label: 'Circle (radius a)', needs: ['a'], calc: d => ({ area: PI * d.a * d.a, perimeter: 2 * PI * d.a, extra: [['Diameter', 2 * d.a]], formula: 'Area = πa², circumference = 2πa' }) },
    semicircle: { label: 'Semicircle (radius a)', needs: ['a'], calc: d => ({ area: PI * d.a * d.a / 2, perimeter: PI * d.a + 2 * d.a, extra: [['Curved edge only', PI * d.a]], formula: 'Area = πa² / 2, perimeter = πa + 2a' }) },
    parallelogram: { label: 'Parallelogram (base a, slanted side b, height h)', needs: ['a', 'b', 'h'], calc: d => {
      if (d.h > d.b * (1 + 1e-12)) L.fail('The height of a parallelogram cannot be more than its slanted side b.');
      return { area: d.a * d.h, perimeter: 2 * (d.a + d.b), extra: [['Angle between a and b', L.fmt(Math.asin(Math.min(1, d.h / d.b)) * 180 / PI, 2) + '°']], formula: 'Area = a × h, perimeter = 2(a + b)' };
    } },
    trapezium: { label: 'Trapezium, equal legs (parallel sides a and b, height h)', needs: ['a', 'b', 'h'], calc: d => {
      const leg = Math.hypot(d.h, (d.a - d.b) / 2);
      return { area: (d.a + d.b) / 2 * d.h, perimeter: d.a + d.b + 2 * leg, extra: [['Each slanted leg', leg]], formula: 'Area = ½(a + b) × h; legs = √(h² + ((a − b)/2)²), assuming equal legs' };
    } },
    rhombus: { label: 'Rhombus (diagonals a and b)', needs: ['a', 'b'], calc: d => {
      const side = Math.hypot(d.a / 2, d.b / 2);
      return { area: d.a * d.b / 2, perimeter: 4 * side, extra: [['Side', side]], formula: 'Area = a × b / 2, side = √((a/2)² + (b/2)²)' };
    } },
    ellipse: { label: 'Ellipse (half-axes a and b)', needs: ['a', 'b'], calc: d => {
      const hh = Math.pow((d.a - d.b) / (d.a + d.b), 2);
      return { area: PI * d.a * d.b, perimeter: PI * (d.a + d.b) * (1 + 3 * hh / (10 + Math.sqrt(4 - 3 * hh))), extra: [], formula: "Area = πab; perimeter by Ramanujan's approximation (very close, no exact formula exists)" };
    } },
    polygon: { label: 'Regular polygon (n sides of length a)', needs: ['a', 'n'], calc: d => {
      const apothem = d.a / (2 * Math.tan(PI / d.n));
      return { area: d.n * d.a * apothem / 2, perimeter: d.n * d.a, extra: [['Apothem (centre to side)', apothem], ['Each interior angle', L.fmt(180 - 360 / d.n, 2) + '°']], formula: 'Area = n × a² / (4 tan(180° / n)), perimeter = n × a' };
    } }
  };
  const FIELD = { a: 'Side a', b: 'Side b', c: 'Side c', h: 'Height h', n: 'Number of sides n' };

  function compute(shape, dims) {
    const s = L.choice(SHAPES, shape, 'shape');
    return s.calc(dims);
  }

  const spec = {
    inputs: [
      { id: 'shape', label: 'Shape', type: 'select', value: 'rectangle', options: Object.keys(SHAPES).map(k => ({ value: k, label: SHAPES[k].label })), help: 'The shape name says which boxes below it uses; the others are ignored.' },
      { id: 'a', label: 'a (side, length, radius or base)', type: 'number', value: '12' },
      { id: 'b', label: 'b (width, second side or diagonal)', type: 'number', value: '8' },
      { id: 'c', label: 'c (third side of a triangle)', type: 'number', value: '' },
      { id: 'h', label: 'h (height)', type: 'number', value: '' },
      { id: 'n', label: 'n (number of sides, regular polygon)', type: 'number', value: '6' },
      { id: 'unit', label: 'Unit', type: 'select', value: 'ft', options: Object.keys(UNITS).map(u => ({ value: u, label: u })) }
    ],
    compute(v) {
      const shape = L.choice(SHAPES, v.shape || 'rectangle', 'shape');
      const unit = v.unit || 'm', toM = L.choice(UNITS, unit, 'unit');
      const d = {};
      for (const f of shape.needs) {
        const raw = v[f] === undefined || v[f] === null ? '' : String(v[f]).trim();
        if (raw === '') L.fail(`${FIELD[f]} is needed for a ${shape.label.split(' (')[0].toLowerCase()}.`);
        d[f] = f === 'n' ? L.num(raw, FIELD[f], { integer: true, min: 3, max: 1000 }) : L.num(raw, FIELD[f], { positive: true, max: 1e9 });
      }
      const r = shape.calc(d);
      const len = x => typeof x === 'string' ? x : L.fmtSmart(x, 4) + ' ' + unit;
      const m2 = r.area * toM * toM;
      const items = [
        { label: 'Area', value: L.fmtSmart(r.area, 4) + ' ' + unit + '²' },
        { label: 'Perimeter', value: r.perimeter === null ? 'Needs all three sides' : len(r.perimeter) }
      ].concat(r.extra.map(([label, x]) => ({ label, value: len(x) })));
      items.push({ label: 'Area in square metres', value: L.fmtSmart(m2, 4) + ' m²' }, { label: 'Area in square feet', value: L.fmtSmart(m2 / (0.3048 * 0.3048), 4) + ' ft²' });
      return { items, note: 'Formula: ' + r.formula + '.' };
    }
  };
  return { meta, spec, SHAPES, compute };
});
