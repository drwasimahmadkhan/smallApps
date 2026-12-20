(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'dosage-by-weight-calculator',
    name: 'Dosage by Weight Calculator',
    tagline: 'mg/kg dosing arithmetic for caregivers',
    features: [
      'Works only with the numbers you type from the prescription or the label: no medicine names and no suggested doses are built in',
      'Dose in mg per kg given per dose, or per day split into equal doses',
      'Weight in kg or pounds (1 lb = 0.45359237 kg exactly)',
      'Liquid strength exactly as printed, such as 120 mg per 5 mL or 100 mg per 1 mL drops',
      'Volume rounded down to your syringe\'s markings, with the exact volume shown too',
      'Checks the dose against the maximum single and daily doses you enter: shows a red warning and no volume when either is passed',
      'Every result says: check this against the label or your doctor or pharmacist before giving any medicine; this tool only does the arithmetic'
    ]
  };

  const DISCLAIMER = 'Check this against the label or your doctor or pharmacist before giving any medicine; this tool only does the arithmetic.';
  const LB_KG = 0.45359237; // the international pound, exactly
  const MAX_KG = 150, MAX_MGKG_DOSE = 100, MAX_MGKG_DAY = 400, MAX_DOSES = 12, MAX_ML = 100;
  const STEPS = { '0.05': 0.05, '0.1': 0.1, '0.2': 0.2, '0.25': 0.25, '0.5': 0.5, '1': 1 };
  const NUMBER_IDS = ['weight', 'mgPerKg', 'dosesPerDay', 'strengthMg', 'strengthMl', 'maxSingle', 'maxDaily'];

  const blank = x => x === undefined || x === null || (typeof x === 'string' && x.trim() === '');
  const mg = n => L.fmtSmart(n, 2) + ' mg';
  const ml = (n, d) => L.fmtSmart(n, d === undefined ? 2 : d) + ' mL';
  const over = (amount, max) => amount > max * (1 + 1e-9); // equal to the maximum is allowed
  const share = (amount, max) => L.fmt(amount / max * 100, 1) + '% of the maximum';

  /** Whole syringe marks of size step that fit in volume (rounded down), without 2.4 / 0.2 = 11.999… losing a mark. */
  function roundDownToStep(volume, step) {
    const marks = Math.floor(volume / step + 1e-9);
    return { marks, volume: L.round(marks * step, 4) };
  }

  /** The arithmetic: dose in mg, exact and measured volume, daily total, and the maximum checks. */
  function plan(o) {
    const kg = o.unit === 'lb' ? o.weight * LB_KG : o.weight;
    const doseMg = o.basis === 'day' ? o.mgPerKg * kg / o.doses : o.mgPerKg * kg;
    const dailyMg = o.basis === 'day' ? o.mgPerKg * kg : doseMg * o.doses;
    const exactMl = doseMg * o.strengthMl / o.strengthMg;
    const r = roundDownToStep(exactMl, o.step);
    const givenMg = r.volume * o.strengthMg / o.strengthMl;
    return { kg, doseMg, dailyMg, exactMl, marks: r.marks, measuredMl: r.volume, givenMg,
      overSingle: over(doseMg, o.maxSingle), overDaily: over(dailyMg, o.maxDaily) };
  }

  function guide() {
    return {
      items: [
        { label: 'Step 1', value: 'Type the weight and pick kg or lb.' },
        { label: 'Step 2', value: 'Type the dose in mg per kg exactly as the prescription says, and whether it is per dose or per day, with the number of doses a day.' },
        { label: 'Step 3', value: 'Type the strength printed on the bottle, such as 120 mg in 5 mL.' },
        { label: 'Step 4', value: 'Type the maximum single dose and maximum daily dose in mg from the label or your doctor, and pick your syringe\'s markings.' }
      ],
      highlightFirst: false,
      note: 'No medicine names or doses are built in: every number comes from you. ' + DISCLAIMER
    };
  }

  const spec = {
    inputs: [
      { id: 'weight', label: 'Weight', type: 'number', value: '', placeholder: 'e.g. the child\'s weight today' },
      { id: 'unit', label: 'Weight unit', type: 'select', value: 'kg', options: [{ value: 'kg', label: 'kg' }, { value: 'lb', label: 'lb (pounds)' }] },
      { id: 'mgPerKg', label: 'Dose in mg per kg (from the prescription or label)', type: 'number', value: '', placeholder: 'as written on the prescription' },
      { id: 'basis', label: 'That mg/kg is', type: 'select', value: 'dose', options: [{ value: 'dose', label: 'per dose (each time)' }, { value: 'day', label: 'per day (split into the doses below)' }] },
      { id: 'dosesPerDay', label: 'Doses a day', type: 'number', value: '', placeholder: 'e.g. 3' },
      { id: 'strengthMg', label: 'Strength: mg (as printed on the bottle)', type: 'number', value: '', placeholder: 'the mg in "120 mg / 5 mL"' },
      { id: 'strengthMl', label: 'Strength: in how many mL', type: 'number', value: '', placeholder: 'the mL in "120 mg / 5 mL"' },
      { id: 'maxSingle', label: 'Maximum single dose, mg (label or doctor)', type: 'number', value: '' },
      { id: 'maxDaily', label: 'Maximum daily dose, mg (label or doctor)', type: 'number', value: '' },
      { id: 'step', label: 'Syringe markings', type: 'select', value: '0.1', options: Object.keys(STEPS).map(k => ({ value: k, label: k + ' mL steps' })) }
    ],
    compute(v) {
      if (NUMBER_IDS.every(k => blank(v[k]))) return guide();
      const unit = L.choice({ kg: 'kg', lb: 'lb' }, blank(v.unit) ? 'kg' : v.unit, 'weight unit');
      const weight = L.num(v.weight, 'the weight', { positive: true });
      const kg = unit === 'lb' ? weight * LB_KG : weight;
      if (kg > MAX_KG) L.fail(`A weight of ${L.fmtSmart(weight, 2)} ${unit}${unit === 'lb' ? ` (${L.fmtSmart(kg, 2)} kg)` : ''} is over ${MAX_KG} kg (about 330 lb), the most this tool accepts. Check the weight and its unit.`);
      const basis = L.choice({ dose: 'dose', day: 'day' }, blank(v.basis) ? 'dose' : v.basis, 'per dose or per day');
      const ceiling = basis === 'day' ? MAX_MGKG_DAY : MAX_MGKG_DOSE;
      const mgPerKg = L.num(v.mgPerKg, 'the dose in mg per kg', { positive: true });
      if (mgPerKg > ceiling) L.fail(`${L.fmtSmart(mgPerKg, 4)} mg/kg per ${basis} is over ${ceiling} mg/kg per ${basis}, more than this tool accepts. Check the prescription: it may be in mg (not mg/kg) or per day rather than per dose.`);
      const doses = L.num(v.dosesPerDay, 'doses a day', { min: 1, max: MAX_DOSES, integer: true });
      if (basis === 'day' && mgPerKg / doses > MAX_MGKG_DOSE) L.fail(`${L.fmtSmart(mgPerKg, 4)} mg/kg a day in ${doses} dose${doses > 1 ? 's' : ''} is ${L.fmtSmart(mgPerKg / doses, 2)} mg/kg each time, over ${MAX_MGKG_DOSE} mg/kg per dose. Check the prescription.`);
      const strengthMg = L.num(v.strengthMg, 'the strength in mg', { positive: true, max: 10000 });
      const strengthMl = L.num(v.strengthMl, 'the strength in mL', { positive: true, max: 1000 });
      const maxSingle = L.num(v.maxSingle, 'the maximum single dose', { positive: true, max: 100000 });
      const maxDaily = L.num(v.maxDaily, 'the maximum daily dose', { positive: true, max: 100000 });
      if (maxSingle > maxDaily) L.fail(`The maximum single dose (${mg(maxSingle)}) cannot be more than the maximum daily dose (${mg(maxDaily)}). Check both numbers on the label.`);
      const step = L.choice(STEPS, blank(v.step) ? '0.1' : String(v.step), 'syringe marking');

      const p = plan({ weight, unit, mgPerKg, basis, doses, strengthMg, strengthMl, maxSingle, maxDaily, step });
      const how = basis === 'day'
        ? `${L.fmtSmart(mgPerKg, 4)} mg/kg a day × ${L.fmtSmart(p.kg, 2)} kg ÷ ${doses} doses`
        : `${L.fmtSmart(mgPerKg, 4)} mg/kg × ${L.fmtSmart(p.kg, 2)} kg`;
      if (p.overSingle || p.overDaily) {
        const why = [];
        if (p.overSingle) why.push(`The dose works out to ${mg(p.doseMg)} each time (${how}), more than the maximum single dose of ${mg(maxSingle)} you entered.`);
        if (p.overDaily) why.push(`${doses} dose${doses > 1 ? 's' : ''} a day come${doses > 1 ? '' : 's'} to ${mg(p.dailyMg)} a day, more than the maximum daily dose of ${mg(maxDaily)} you entered.`);
        L.fail('WARNING: do not give this dose. ' + why.join(' ') + ' No volume is shown. Recheck the weight, the mg/kg and the maximums, and ask your doctor or pharmacist. ' + DISCLAIMER);
      }
      if (p.exactMl > MAX_ML) L.fail(`One dose would be ${ml(p.exactMl)} of this liquid, over ${MAX_ML} mL. Check the strength (mg and mL) as printed on the bottle. ${DISCLAIMER}`);
      if (p.marks === 0) L.fail(`One dose is ${ml(p.exactMl, 3)}, less than one ${step} mL marking, so it cannot be measured on this syringe. Choose finer markings or ask your pharmacist for a smaller syringe. ${DISCLAIMER}`);

      const short = (1 - p.givenMg / p.doseMg) * 100;
      const exactOnMark = short < 1e-6;
      const notes = [DISCLAIMER];
      if (basis === 'day') notes.push(`The daily amount is split into ${doses} equal doses.`);
      if (!exactOnMark) notes.push(`The volume is rounded down to the ${step} mL markings so it never goes over the dose; it gives ${L.fmt(short, 1)}% less than the exact dose.` +
        (short > 10 ? ' That is a big difference: a syringe with finer markings measures closer.' : ''));
      return {
        items: [
          { label: 'Measure each dose', value: `${ml(p.measuredMl)} (on ${step} mL markings)` },
          { label: 'Exact volume', value: ml(p.exactMl, 3) + (exactOnMark ? ' (falls exactly on a marking)' : ' (before rounding down)') },
          { label: 'Dose each time', value: `${mg(p.doseMg)} (${how})` },
          { label: 'The measured volume gives', value: mg(p.givenMg) },
          { label: 'Daily total', value: `${mg(p.dailyMg)} in ${doses} dose${doses > 1 ? 's' : ''} (${ml(p.measuredMl * doses)} measured)` },
          { label: 'Weight used', value: unit === 'lb' ? `${L.fmtSmart(weight, 2)} lb = ${L.fmtSmart(p.kg, 2)} kg` : `${L.fmtSmart(weight, 2)} kg` },
          { label: 'Strength', value: `${L.fmtSmart(strengthMg, 2)} mg in ${L.fmtSmart(strengthMl, 2)} mL = ${L.fmtSmart(strengthMg / strengthMl, 3)} mg per mL` }
        ],
        table: {
          caption: 'Checks against the maximums you entered',
          columns: ['Check', 'This plan', 'Maximum', 'Result'],
          rows: [
            ['Each dose', mg(p.doseMg), mg(maxSingle), 'Within: ' + share(p.doseMg, maxSingle)],
            ['Each day', mg(p.dailyMg), mg(maxDaily), 'Within: ' + share(p.dailyMg, maxDaily)]
          ]
        },
        note: notes.join(' ')
      };
    }
  };
  return { meta, spec, plan, roundDownToStep, DISCLAIMER, LB_KG };
});
