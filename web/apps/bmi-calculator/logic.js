(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'bmi-calculator', name: 'BMI Calculator', tagline: 'Body mass index with healthy range',
    features: ['Metric (kg, cm) or imperial (lb, feet and inches)', 'WHO category and the Asian cut-offs', 'Healthy weight range for your height'] };
  function bmi(kg, m) { return kg / (m * m); }
  function category(b, asian) {
    const c = asian ? [[18.5, 'Underweight'], [23, 'Healthy'], [27.5, 'Overweight'], [Infinity, 'Obese']] : [[18.5, 'Underweight'], [25, 'Healthy'], [30, 'Overweight'], [Infinity, 'Obese']];
    return c.find(x => b < x[0])[1];
  }
  const spec = {
    inputs: [
      { id: 'units', label: 'Units', type: 'select', value: 'metric', options: [{ value: 'metric', label: 'kg and cm' }, { value: 'imperial', label: 'lb and feet/inches' }] },
      { id: 'weight', label: 'Weight (kg or lb)', type: 'number', value: '72' },
      { id: 'height', label: 'Height (cm, or feet)', type: 'number', value: '172' },
      { id: 'inches', label: 'Extra inches (imperial only)', type: 'number', value: '0' },
      { id: 'asian', label: 'Use Asian cut-offs (recommended for South Asians)', type: 'checkbox', value: true }
    ],
    compute(v) {
      let kg = L.num(v.weight, 'Weight', { positive: true, max: 1000 }), m;
      if (v.units === 'imperial') {
        kg *= 0.45359237;
        const ft = L.num(v.height, 'Feet', { positive: true, max: 9 }), inch = L.num(v.inches || '0', 'Inches', { min: 0, max: 11.99 });
        m = (ft * 12 + inch) * 0.0254;
      } else m = L.num(v.height, 'Height (cm)', { min: 50, max: 272 }) / 100;
      const b = bmi(kg, m), lim = v.asian ? 23 : 25;
      const lo = 18.5 * m * m, hi = lim * m * m, f = v.units === 'imperial' ? 1 / 0.45359237 : 1, u = v.units === 'imperial' ? ' lb' : ' kg';
      if (v.units !== 'metric' && v.units !== 'imperial') L.fail('Choose the units.');
      const toGo = kg < lo ? `gain ${L.fmt((lo - kg) * f, 1)}${u}` : kg > hi ? `lose ${L.fmt((kg - hi) * f, 1)}${u}` : 'you are in the healthy range';
      return { items: [{ label: 'BMI', value: L.fmt(b, 1) }, { label: 'Category', value: category(b, v.asian) },
        { label: 'Healthy weight for your height', value: L.fmt(lo * f, 1) + ' – ' + L.fmt(hi * f, 1) + u },
        { label: 'To reach the healthy range', value: toGo },
        { label: 'BMI Prime (BMI ÷ ' + lim + ')', value: L.fmt(b / lim, 2) }],
        note: 'BMI is a screening number, not a diagnosis. It does not account for muscle, age or pregnancy.' };
    }
  };
  return { meta, spec, bmi, category };
});
