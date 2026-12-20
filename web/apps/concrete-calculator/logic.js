(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'concrete-calculator', name: 'Concrete Calculator', tagline: 'Concrete volume and bags',
    features: ['Slabs, footings and beams, or round columns', 'Feet and inches, or metres and centimetres', 'Nominal mixes 1:1:2 to 1:3:6', 'Cement bags, sand and crush (bajri) to order'] };

  const CFT_PER_M3 = 35.3146667;
  const DRY_FACTOR = 1.54; // dry materials needed for one unit of wet concrete
  const BAG_M3 = 50 / 1440; // a 50 kg cement bag at 1,440 kg per cubic metre
  const MIXES = { '1:1:2': [1, 1, 2], '1:1.5:3': [1, 1.5, 3], '1:2:4': [1, 2, 4], '1:3:6': [1, 3, 6] };
  const MIX_LABELS = { '1:1:2': '1:1:2 (about M25, heavy-duty)', '1:1.5:3': '1:1.5:3 (about M20, columns, beams, roof slab)', '1:2:4': '1:2:4 (about M15, floors, footings)', '1:3:6': '1:3:6 (about M10, blinding/PCC)' };

  /** Wet volume in cubic metres of `count` pieces. */
  function volumeM3(shape, units, len, wid, thick, dia, count) {
    const big = units === 'ft' ? 0.3048 : 1, small = units === 'ft' ? 0.0254 : 0.01;
    if (shape === 'round') return Math.PI * Math.pow(dia * small / 2, 2) * len * big * count;
    return len * big * wid * big * thick * small * count;
  }
  /** Cement bags and sand and crush volumes (m³) for a wet volume, mix parts and wastage fraction. */
  function materials(wetM3, parts, wastage) {
    const dry = wetM3 * DRY_FACTOR * (1 + wastage), sum = parts[0] + parts[1] + parts[2];
    const cement = dry * parts[0] / sum;
    return { dry, cement, bags: cement / BAG_M3, sand: dry * parts[1] / sum, crush: dry * parts[2] / sum };
  }

  const spec = {
    inputs: [
      { id: 'shape', label: 'Shape', type: 'select', value: 'rect', options: [{ value: 'rect', label: 'Slab, footing or beam (rectangular)' }, { value: 'round', label: 'Round column' }] },
      { id: 'units', label: 'Measured in', type: 'select', value: 'ft', options: [{ value: 'ft', label: 'Feet, with thickness and diameter in inches' }, { value: 'm', label: 'Metres, with thickness and diameter in cm' }] },
      { id: 'len', label: 'Length (or column height)', type: 'number', value: '10' },
      { id: 'wid', label: 'Width (rectangular only)', type: 'number', value: '10' },
      { id: 'thick', label: 'Thickness or depth, in inches or cm (rectangular only)', type: 'number', value: '4' },
      { id: 'dia', label: 'Diameter, in inches or cm (round only)', type: 'number', value: '12' },
      { id: 'count', label: 'How many', type: 'number', value: '1' },
      { id: 'mix', label: 'Mix (cement : sand : crush)', type: 'select', value: '1:2:4', options: Object.keys(MIXES).map(k => ({ value: k, label: MIX_LABELS[k] })) },
      { id: 'waste', label: 'Wastage (%)', type: 'number', value: '5' }
    ],
    compute(v) {
      const shape = v.shape === 'round' ? 'round' : v.shape === 'rect' ? 'rect' : L.fail('Choose a shape.');
      const units = v.units === 'm' ? 'm' : v.units === 'ft' ? 'ft' : L.fail('Choose feet or metres.');
      const bigMax = units === 'ft' ? 3000 : 1000, smallMax = units === 'ft' ? 240 : 600;
      const len = L.num(v.len, shape === 'round' ? 'Column height' : 'Length', { positive: true, max: bigMax });
      let wid = 0, thick = 0, dia = 0;
      if (shape === 'round') dia = L.num(v.dia, 'Diameter', { positive: true, max: smallMax });
      else { wid = L.num(v.wid, 'Width', { positive: true, max: bigMax }); thick = L.num(v.thick, 'Thickness', { positive: true, max: smallMax }); }
      const count = L.num(v.count, 'How many', { integer: true, min: 1, max: 10000 });
      const parts = L.choice(MIXES, v.mix, 'mix');
      const waste = L.num(v.waste, 'Wastage', { min: 0, max: 50 }) / 100;
      const wet = volumeM3(shape, units, len, wid, thick, dia, count);
      if (wet > 100000) L.fail('That is more than 100,000 cubic metres of concrete. Please check the sizes.');
      const m = materials(wet, parts, waste);
      const bags = Math.ceil(m.bags - 1e-9);
      return {
        items: [
          { label: 'Concrete volume', value: `${L.fmt(wet * CFT_PER_M3, 2)} cft (${L.fmt(wet, 3)} m³)`, highlight: true },
          { label: 'Cement', value: `${bags.toLocaleString('en-US')} bags of 50 kg (${L.fmt(m.bags, 2)} exactly)` },
          { label: 'Sand', value: `${L.fmt(m.sand * CFT_PER_M3, 1)} cft (${L.fmt(m.sand, 3)} m³)` },
          { label: 'Crush / bajri', value: `${L.fmt(m.crush * CFT_PER_M3, 1)} cft (${L.fmt(m.crush, 3)} m³)` },
          { label: 'Dry material volume', value: `${L.fmt(m.dry * CFT_PER_M3, 2)} cft` }
        ],
        bars: [{ label: 'Cement', value: m.cement * CFT_PER_M3, display: L.fmt(m.cement * CFT_PER_M3, 1) + ' cft' }, { label: 'Sand', value: m.sand * CFT_PER_M3, display: L.fmt(m.sand * CFT_PER_M3, 1) + ' cft' }, { label: 'Crush', value: m.crush * CFT_PER_M3, display: L.fmt(m.crush * CFT_PER_M3, 1) + ' cft' }],
        note: 'Nominal mix by volume: dry materials = wet volume x 1.54, one 50 kg bag = 0.0347 m³ (1.226 cft). Wastage is added to the materials. For structural work follow your engineer\'s design mix.'
      };
    }
  };
  return { meta, spec, volumeM3, materials };
});
