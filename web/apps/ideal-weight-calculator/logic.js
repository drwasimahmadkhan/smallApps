(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'ideal-weight-calculator', name: 'Ideal Weight Calculator', tagline: 'Healthy weight range for your height',
    features: ['Healthy range from BMI 18.5 to 24.9', 'Asian cut-off option (18.5 to 22.9)', 'Height in cm or feet and inches', 'Shows the common formulas side by side'] };
  function heightCm(v) {
    const unit = L.choice({ cm: 'cm', ftin: 'ftin' }, String(v.unit || 'cm'), 'height unit');
    if (unit === 'ftin') {
      const ft = L.num(v.feet, 'Feet', { min: 2, max: 8 });
      const inch = String(v.inches === undefined ? '' : v.inches).trim() === '' ? 0 : L.num(v.inches, 'Inches', { min: 0 });
      if (inch >= 12) L.fail('Inches must be from 0 to 11.');
      if (inch > 0 && !Number.isInteger(ft)) L.fail('Enter whole feet when you also give inches, for example 5 feet 7 inches.');
      const cm = (ft * 12 + inch) * 2.54;
      if (cm > 250) L.fail('Height must be at most 250 cm (8 feet 2 inches).');
      return cm;
    }
    return L.num(v.cm, 'Height', { min: 60, max: 250 });
  }
  function range(cm, asian) { const m = cm / 100; return [18.5 * m * m, (asian ? 22.9 : 24.9) * m * m]; }
  function formulas(cm, sex) {
    const over = Math.max(0, cm / 2.54 - 60), male = sex === 'male';
    return { Devine: (male ? 50 : 45.5) + 2.3 * over, Robinson: (male ? 52 : 49) + (male ? 1.9 : 1.7) * over, Miller: (male ? 56.2 : 53.1) + (male ? 1.41 : 1.36) * over, Hamwi: (male ? 48 : 45.5) + (male ? 2.7 : 2.2) * over };
  }
  const spec = {
    inputs: [
      { id: 'unit', label: 'Height in', type: 'select', value: 'cm', options: [{ value: 'cm', label: 'Centimetres' }, { value: 'ftin', label: 'Feet and inches' }] },
      { id: 'cm', label: 'Height (cm)', type: 'number', value: '170' },
      { id: 'feet', label: 'Feet', type: 'number', value: '5' },
      { id: 'inches', label: 'Inches', type: 'number', value: '7' },
      { id: 'sex', label: 'Sex (for the formulas)', type: 'select', value: 'male', options: [{ value: 'male', label: 'Male' }, { value: 'female', label: 'Female' }] },
      { id: 'asian', label: 'Use Asian BMI cut-offs (South Asian, East Asian)', type: 'checkbox', value: true }
    ],
    compute(v) {
      if (v.sex !== 'male' && v.sex !== 'female') L.fail('Choose male or female for the formulas.');
      const cm = heightCm(v), [lo, hi] = range(cm, v.asian), f = formulas(cm, v.sex);
      const mid = (lo + hi) / 2;
      return { items: [{ label: 'Healthy weight range', value: `${L.fmt(lo, 1)} – ${L.fmt(hi, 1)} kg`, highlight: true }, { label: 'In pounds', value: `${L.fmt(lo / 0.45359237, 0)} – ${L.fmt(hi / 0.45359237, 0)} lb` },
        { label: 'Middle of the range', value: L.fmt(mid, 1) + ' kg' }, { label: 'Height', value: L.fmt(cm, 1) + ' cm' }],
        table: { caption: 'Classic formulas (single values, less reliable than the range)', columns: ['Formula', 'kg'], rows: Object.entries(f).map(([k, x]) => [k, L.fmt(x, 1)]) },
        note: 'A range for adults. It does not account for muscle, pregnancy or age; a doctor can advise for your situation.' + (cm < 152.4 ? ' The classic formulas start at 5 feet (152.4 cm), so below that they only give their base value.' : '') };
    }
  };
  return { meta, spec, range, heightCm, formulas };
});
