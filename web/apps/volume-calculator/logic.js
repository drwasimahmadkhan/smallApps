(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'volume-calculator', name: 'Volume Calculator', tagline: 'Volume of cubes, cylinders, spheres and cones',
    features: ['Cube, cuboid, cylinder, sphere, hemisphere, cone and square pyramid', 'Radius or diameter', 'Capacity in litres and gallons (handy for water tanks)', 'Total surface area and the formula used'] };

  const UNITS = { mm: 0.001, cm: 0.01, m: 1, in: 0.0254, ft: 0.3048 };
  const PI = Math.PI;
  const SHAPES = {
    cube: { label: 'Cube (side a)', needs: ['a'], calc: d => ({ volume: d.a ** 3, surface: 6 * d.a ** 2, extra: [], formula: 'V = a³, surface = 6a²' }) },
    cuboid: { label: 'Cuboid / box (length a, width b, height h)', needs: ['a', 'b', 'h'], calc: d => ({ volume: d.a * d.b * d.h, surface: 2 * (d.a * d.b + d.a * d.h + d.b * d.h), extra: [], formula: 'V = a × b × h, surface = 2(ab + ah + bh)' }) },
    cylinder: { label: 'Cylinder (radius a, height h)', round: true, needs: ['a', 'h'], calc: d => ({ volume: PI * d.a ** 2 * d.h, surface: 2 * PI * d.a * (d.a + d.h), extra: [['Curved side only', 2 * PI * d.a * d.h, 2]], formula: 'V = πa²h, surface = 2πa(a + h)' }) },
    sphere: { label: 'Sphere (radius a)', round: true, needs: ['a'], calc: d => ({ volume: 4 / 3 * PI * d.a ** 3, surface: 4 * PI * d.a ** 2, extra: [], formula: 'V = 4/3 πa³, surface = 4πa²' }) },
    hemisphere: { label: 'Hemisphere (radius a)', round: true, needs: ['a'], calc: d => ({ volume: 2 / 3 * PI * d.a ** 3, surface: 3 * PI * d.a ** 2, extra: [], formula: 'V = 2/3 πa³, surface with the flat base = 3πa²' }) },
    cone: { label: 'Cone (radius a, height h)', round: true, needs: ['a', 'h'], calc: d => {
      const slant = Math.hypot(d.a, d.h);
      return { volume: PI * d.a ** 2 * d.h / 3, surface: PI * d.a * (d.a + slant), extra: [['Slant height', slant, 1]], formula: 'V = πa²h / 3, surface = πa(a + slant), slant = √(a² + h²)' };
    } },
    pyramid: { label: 'Square pyramid (base side a, height h)', needs: ['a', 'h'], calc: d => {
      const slant = Math.hypot(d.a / 2, d.h);
      return { volume: d.a ** 2 * d.h / 3, surface: d.a ** 2 + 2 * d.a * slant, extra: [['Slant height of each face', slant, 1]], formula: 'V = a²h / 3, surface = a² + 2a × slant, slant = √((a/2)² + h²)' };
    } }
  };
  const FIELD = { a: 'Side or radius a', b: 'Width b', h: 'Height h' };
  const L_PER_M3 = 1000, IMP_GAL = 4.54609, US_GAL = 3.785411784;

  function compute(shape, dims) { return L.choice(SHAPES, shape, 'shape').calc(dims); }

  const spec = {
    inputs: [
      { id: 'shape', label: 'Shape', type: 'select', value: 'cylinder', options: Object.keys(SHAPES).map(k => ({ value: k, label: SHAPES[k].label })), help: 'The shape name says which boxes it uses; the others are ignored.' },
      { id: 'a', label: 'a (side, length or radius)', type: 'number', value: '0.5' },
      { id: 'b', label: 'b (width, boxes only)', type: 'number', value: '' },
      { id: 'h', label: 'h (height)', type: 'number', value: '1.2' },
      { id: 'diameter', label: 'I measured the diameter (across), not the radius', type: 'checkbox', value: false },
      { id: 'unit', label: 'Unit', type: 'select', value: 'm', options: Object.keys(UNITS).map(u => ({ value: u, label: u })) }
    ],
    compute(v) {
      const shape = L.choice(SHAPES, v.shape || 'cylinder', 'shape');
      const unit = v.unit || 'm', toM = L.choice(UNITS, unit, 'unit');
      const d = {};
      for (const f of shape.needs) {
        const raw = v[f] === undefined || v[f] === null ? '' : String(v[f]).trim();
        if (raw === '') L.fail(`${FIELD[f]} is needed for a ${shape.label.split(' (')[0].toLowerCase()}.`);
        d[f] = L.num(raw, FIELD[f], { positive: true, max: 1e6 });
      }
      const dia = v.diameter === true || v.diameter === 'true';
      if (dia && shape.round) d.a /= 2;
      const r = shape.calc(d);
      const m3 = r.volume * toM ** 3, litres = m3 * L_PER_M3;
      const items = [
        { label: 'Volume', value: L.fmtSmart(r.volume, 4) + ' ' + unit + '³' },
        { label: 'Capacity', value: litres < 1 ? L.fmtSmart(litres, 4) + ' litres (' + L.fmtSmart(litres * 1000, 2) + ' ml)' : L.fmtSmart(litres, 2) + ' litres' },
        { label: 'Gallons', value: L.fmtSmart(litres / IMP_GAL, 2) + ' imperial (UK) or ' + L.fmtSmart(litres / US_GAL, 2) + ' US' },
        { label: 'Total surface area', value: L.fmtSmart(r.surface, 4) + ' ' + unit + '²' }
      ].concat(r.extra.map(([label, x, pow]) => ({ label, value: L.fmtSmart(x, 4) + ' ' + unit + (pow === 2 ? '²' : '') })));
      if (m3 >= 1) items.push({ label: 'In cubic metres', value: L.fmtSmart(m3, 4) + ' m³' });
      const notes = ['Formula: ' + r.formula + (dia && shape.round ? ' (radius = half the diameter you typed)' : '') + '.'];
      if (dia && !shape.round) notes.push('The diameter box only applies to round shapes, so it was ignored.');
      notes.push('Capacity is the inside volume: measure inside a tank, not the outside walls. Water tank sellers in Pakistan often quote imperial gallons.');
      return { items, note: notes.join(' ') };
    }
  };
  return { meta, spec, SHAPES, compute };
});
