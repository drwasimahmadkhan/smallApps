(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'waist-to-hip-ratio', name: 'Waist-to-Hip Ratio', tagline: 'Health risk from waist and hip measurement',
    features: ['Waist-to-hip ratio against the WHO cut-offs (0.90 men, 0.85 women)', 'Waist size on its own, with South Asian or general cut-offs', 'Waist-to-height ratio if you add your height', 'Centimetres or inches'] };

  const UNITS = { cm: 1, in: 2.54 };
  // WHO (2008) waist-to-hip ratio: at or above this, risk of metabolic complications is substantially increased.
  const WHR_CUT = { male: 0.90, female: 0.85 };
  // Waist in cm: [increased, substantially increased]. South Asian: IDF / WHO Asian advice (one cut-off).
  const WAIST_CUT = { asian: { male: [90, 90], female: [80, 80] }, general: { male: [94, 102], female: [80, 88] } };

  function whrRisk(sex, r) { return r >= WHR_CUT[sex] ? 'Substantially increased risk' : 'Low risk'; }
  function waistRisk(sex, cm, set) {
    const [a, b] = WAIST_CUT[set][sex];
    return cm >= b && b > a ? 'Substantially increased risk' : cm >= a ? 'Increased risk' : 'Low risk';
  }
  function whtrRisk(r) { return r >= 0.6 ? 'High risk' : r >= 0.5 ? 'Increased risk' : r < 0.4 ? 'Low: check you are not underweight' : 'Healthy'; }

  const spec = {
    inputs: [
      { id: 'sex', label: 'Sex', type: 'select', value: 'male', options: [{ value: 'male', label: 'Male' }, { value: 'female', label: 'Female' }] },
      { id: 'unit', label: 'Measurements in', type: 'select', value: 'cm', options: [{ value: 'cm', label: 'Centimetres' }, { value: 'in', label: 'Inches' }] },
      { id: 'waist', label: 'Waist (midway between the lowest rib and the hip bone)', type: 'number', value: '94' },
      { id: 'hip', label: 'Hip (widest part of the buttocks)', type: 'number', value: '100' },
      { id: 'height', label: 'Height (optional, same unit)', type: 'number', value: '172' },
      { id: 'asian', label: 'Use South Asian waist cut-offs (recommended for Pakistanis)', type: 'checkbox', value: true }
    ],
    compute(v) {
      const sex = v.sex || 'male';
      L.choice(WHR_CUT, sex, 'sex');
      const f = L.choice(UNITS, v.unit || 'cm', 'unit');
      const u = v.unit === 'in' ? 'in' : 'cm';
      const lim = (lo, hi) => ({ min: L.round(lo / f, 1), max: L.round(hi / f, 1) });
      const waist = L.num(v.waist, 'Waist', lim(40, 200));
      const hip = L.num(v.hip, 'Hip', lim(50, 200));
      const hText = v.height === undefined || v.height === null ? '' : String(v.height).trim();
      const height = hText === '' ? null : L.num(hText, 'Height', lim(100, 250));
      const r = waist / hip;
      if (r < 0.5 || r > 1.6) L.fail(`A waist-to-hip ratio of ${L.fmt(r, 2)} is outside the human range. Check that waist and hip are not swapped and use the same unit.`);
      // Show 3 decimals when 2 would round up to the cut-off and hide which side of it the ratio is on.
      const ratioText = L.fmt(r, 2) === L.fmt(WHR_CUT[sex], 2) && r < WHR_CUT[sex] ? L.fmt(Math.floor(r * 1000 + 1e-9) / 1000, 3) : L.fmt(r, 2);
      const set = v.asian === false || v.asian === 'false' ? 'general' : 'asian';
      const waistCm = waist * f, cut = WAIST_CUT[set][sex];
      const items = [
        { label: 'Waist-to-hip ratio', value: ratioText },
        { label: 'Risk by waist-to-hip ratio', value: whrRisk(sex, r) + ' (WHO cut-off ' + L.fmt(WHR_CUT[sex], 2) + ')' },
        { label: 'Body shape', value: r >= WHR_CUT[sex] ? 'Apple (fat around the middle)' : 'Pear (fat lower down)' },
        { label: 'Risk by waist size', value: waistRisk(sex, waistCm, set) + ' (from ' + (u === 'in' ? L.fmt(cut[0] / 2.54, 1) + ' in' : cut[0] + ' cm') + ')' }
      ];
      if (height !== null) {
        const w = waist / height;
        items.push({ label: 'Waist-to-height ratio', value: L.fmt(w, 2) + ': ' + whtrRisk(w) });
        items.push({ label: 'Waist to aim for (half your height)', value: 'under ' + L.fmt(height / 2, 1) + ' ' + u });
      }
      const target = WHR_CUT[sex] * hip;
      if (r >= WHR_CUT[sex]) items.push({ label: 'Waist for a ratio under ' + L.fmt(WHR_CUT[sex], 2) + ' at this hip size', value: 'under ' + L.fmt(target, 1) + ' ' + u });
      return {
        items,
        bars: [{ label: 'Your ratio', value: r, max: 1.2, display: ratioText }, { label: 'WHO cut-off', value: WHR_CUT[sex], max: 1.2, display: L.fmt(WHR_CUT[sex], 2) }],
        note: 'For adults; not meaningful in pregnancy or for children. Measure on bare skin after breathing out, tape level and snug. These are screening signs of heart disease and diabetes risk, not a diagnosis. Cut-offs: WHO 2008 for the ratio, IDF South Asian (90 cm men, 80 cm women) or general WHO (94/102 cm men, 80/88 cm women) for waist size, and 0.5 for waist-to-height.'
      };
    }
  };
  return { meta, spec, whrRisk, waistRisk, whtrRisk };
});
