(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'child-growth-percentile',
    name: 'Child Growth Percentile',
    tagline: 'Height and weight percentile for children',
    features: [
      'WHO Child Growth Standards (2006), birth to 5 years, boys and girls',
      'Weight-for-age and length/height-for-age z-scores and percentiles with the WHO LMS method',
      'Age worked out in days from the date of birth and the date measured',
      'WHO rule for lying length (under 2 years) and standing height (2 years and over): 0.7 cm added or taken off when measured the other way',
      'The WHO 3rd, 15th, 50th, 85th and 97th percentile weight and height at the child\'s age, with the WHO -2 SD and +2 SD cut-offs',
      'Plain-language WHO categories (underweight, stunted) and a reminder that this is not a diagnosis'
    ]
  };

  /*
   * WHO Child Growth Standards (WHO Multicentre Growth Reference Study Group, 2006), monthly L, M, S values
   * from WHO's tables "Weight-for-age, birth to 5 years" (wfa_boys_0-to-5-years / wfa_girls_0-to-5-years) and
   * "Length/height-for-age, birth to 5 years" (lhfa: length 0-24 months, height 24-60 months; for length and
   * height L = 1, so only M and S are stored). Row k is k completed months (k x 30.4375 days).
   * Each string: rows separated by commas; a row is "L M S" (weight) or "M S" (length/height).
   */
  const RAW = {
    wfaBoys: '0.3487 3.3464 0.14602,0.2297 4.4709 0.13395,0.197 5.5675 0.12385,0.1738 6.3762 0.11727,0.1553 7.0023 0.11316,0.1395 7.5105 0.1108,0.1257 7.934 0.10958,0.1134 8.297 0.10902,0.1021 8.6151 0.10882,0.0917 8.9014 0.10881,0.082 9.1649 0.10891,0.073 9.4122 0.10906,0.0644 9.6479 0.10925,0.0563 9.8749 0.10949,0.0487 10.0953 0.10976,0.0413 10.3108 0.11007,0.0343 10.5228 0.11041,0.0275 10.7319 0.11079,0.0211 10.9385 0.11119,0.0148 11.143 0.11164,0.0087 11.3462 0.11211,0.0029 11.5486 0.11261,-0.0028 11.7504 0.11314,-0.0083 11.9514 0.11369,-0.0137 12.1515 0.11426,-0.0189 12.3502 0.11485,-0.024 12.5466 0.11544,-0.0289 12.7401 0.11604,-0.0337 12.9303 0.11664,-0.0385 13.1169 0.11723,-0.0431 13.3 0.11781,-0.0476 13.4798 0.11839,-0.052 13.6567 0.11896,-0.0564 13.8309 0.11953,-0.0606 14.0031 0.12008,-0.0648 14.1736 0.12062,-0.0689 14.3429 0.12116,-0.0729 14.5113 0.12168,-0.0769 14.6791 0.1222,-0.0808 14.8466 0.12271,-0.0846 15.014 0.12322,-0.0883 15.1813 0.12373,-0.092 15.3486 0.12425,-0.0957 15.5158 0.12478,-0.0993 15.6828 0.12531,-0.1028 15.8497 0.12586,-0.1063 16.0163 0.12643,-0.1097 16.1827 0.127,-0.1131 16.3489 0.12759,-0.1165 16.515 0.12819,-0.1198 16.6811 0.1288,-0.123 16.8471 0.12943,-0.1262 17.0132 0.13005,-0.1294 17.1792 0.13069,-0.1325 17.3452 0.13133,-0.1356 17.5111 0.13197,-0.1387 17.6768 0.13261,-0.1417 17.8422 0.13325,-0.1447 18.0073 0.13389,-0.1477 18.1722 0.13453,-0.1506 18.3366 0.13517',
    wfaGirls: '0.3809 3.2322 0.14171,0.1714 4.1873 0.13724,0.0962 5.1282 0.13,0.0402 5.8458 0.12619,-0.005 6.4237 0.12402,-0.043 6.8985 0.12274,-0.0756 7.297 0.12204,-0.1039 7.6422 0.12178,-0.1288 7.9487 0.12181,-0.1507 8.2254 0.12199,-0.17 8.48 0.12223,-0.1872 8.7192 0.12247,-0.2024 8.9481 0.12268,-0.2158 9.1699 0.12283,-0.2278 9.387 0.12294,-0.2384 9.6008 0.12299,-0.2478 9.8124 0.12303,-0.2562 10.0226 0.12306,-0.2637 10.2315 0.12309,-0.2703 10.4393 0.12315,-0.2762 10.6464 0.12323,-0.2815 10.8534 0.12335,-0.2862 11.0608 0.1235,-0.2903 11.2688 0.12369,-0.2941 11.4775 0.1239,-0.2975 11.6864 0.12414,-0.3005 11.8947 0.12441,-0.3032 12.1015 0.12472,-0.3057 12.3059 0.12506,-0.308 12.5073 0.12545,-0.3101 12.7055 0.12587,-0.312 12.9006 0.12633,-0.3138 13.093 0.12683,-0.3155 13.2837 0.12737,-0.3171 13.4731 0.12794,-0.3186 13.6618 0.12855,-0.3201 13.8503 0.12919,-0.3216 14.0385 0.12988,-0.323 14.2265 0.13059,-0.3243 14.414 0.13135,-0.3257 14.601 0.13213,-0.327 14.7873 0.13293,-0.3283 14.9727 0.13376,-0.3296 15.1573 0.1346,-0.3309 15.341 0.13545,-0.3322 15.524 0.1363,-0.3335 15.7064 0.13716,-0.3348 15.8882 0.138,-0.3361 16.0697 0.13884,-0.3374 16.2511 0.13968,-0.3387 16.4322 0.14051,-0.34 16.6133 0.14132,-0.3414 16.7942 0.14213,-0.3427 16.9748 0.14293,-0.344 17.1551 0.14371,-0.3453 17.3347 0.14448,-0.3466 17.5136 0.14525,-0.3479 17.6916 0.146,-0.3492 17.8686 0.14675,-0.3505 18.0445 0.14748,-0.3518 18.2193 0.14821',
    lhBoys: '49.8842 0.03795,54.7244 0.03557,58.4249 0.03424,61.4292 0.03328,63.886 0.03257,65.9026 0.03204,67.6236 0.03165,69.1645 0.03139,70.5994 0.03124,71.9687 0.03117,73.2812 0.03118,74.5388 0.03125,75.7488 0.03137,76.9186 0.03154,78.0497 0.03174,79.1458 0.03197,80.2113 0.03222,81.2487 0.0325,82.2587 0.03279,83.2418 0.0331,84.1996 0.03342,85.1348 0.03376,86.0477 0.0341,86.941 0.03445,87.8161 0.03479',
    htBoys: '87.1161 0.03507,87.972 0.03542,88.8065 0.03576,89.6197 0.0361,90.412 0.03642,91.1828 0.03674,91.9327 0.03704,92.6631 0.03733,93.3753 0.03761,94.0711 0.03787,94.7532 0.03812,95.4236 0.03836,96.0835 0.03858,96.7337 0.03879,97.3749 0.039,98.0073 0.03919,98.631 0.03937,99.2459 0.03954,99.8515 0.03971,100.4485 0.03986,101.0374 0.04002,101.6186 0.04016,102.1933 0.04031,102.7625 0.04045,103.3273 0.04059,103.8886 0.04073,104.4473 0.04086,105.0041 0.041,105.5596 0.04113,106.1138 0.04126,106.6668 0.04139,107.2188 0.04152,107.7697 0.04165,108.3198 0.04177,108.8689 0.0419,109.417 0.04202,109.9638 0.04214',
    lhGirls: '49.1477 0.0379,53.6872 0.0364,57.0673 0.03568,59.8029 0.0352,62.0899 0.03486,64.0301 0.03463,65.7311 0.03448,67.2873 0.03441,68.7498 0.0344,70.1435 0.03444,71.4818 0.03452,72.771 0.03464,74.015 0.03479,75.2176 0.03496,76.3817 0.03514,77.5099 0.03534,78.6055 0.03555,79.671 0.03576,80.7079 0.03598,81.7182 0.0362,82.7036 0.03643,83.6654 0.03666,84.604 0.03688,85.5202 0.03711,86.4153 0.03734',
    htGirls: '85.7153 0.03764,86.5904 0.03786,87.4462 0.03808,88.283 0.0383,89.1004 0.03851,89.8991 0.03872,90.6797 0.03893,91.443 0.03913,92.1906 0.03933,92.9239 0.03952,93.6444 0.03971,94.3533 0.03989,95.0515 0.04006,95.7399 0.04024,96.4187 0.04041,97.0885 0.04057,97.7493 0.04073,98.4015 0.04089,99.0448 0.04105,99.6795 0.0412,100.3058 0.04135,100.9238 0.0415,101.5337 0.04164,102.136 0.04179,102.7312 0.04193,103.3197 0.04206,103.9021 0.0422,104.4786 0.04233,105.0494 0.04246,105.6148 0.04259,106.1748 0.04272,106.7295 0.04285,107.2788 0.04298,107.8227 0.0431,108.3613 0.04322,108.8948 0.04334,109.4233 0.04347'
  };
  const rows = s => s.split(',').map(r => r.split(' ').map(Number));
  const lms3 = s => rows(s).map(r => ({ l: r[0], m: r[1], s: r[2] }));
  const lms2 = s => rows(s).map(r => ({ l: 1, m: r[0], s: r[1] }));
  const TABLES = {
    boy: { wfa: lms3(RAW.wfaBoys), length: lms2(RAW.lhBoys), height: lms2(RAW.htBoys) },
    girl: { wfa: lms3(RAW.wfaGirls), length: lms2(RAW.lhGirls), height: lms2(RAW.htGirls) }
  };

  const DAYS_PER_MONTH = 30.4375; // WHO: 365.25 / 12
  const MAX_DAYS = 1826;          // 60 months = 1826.25 days; the 0-5 year standards end there
  const STANDING_FROM_DAYS = 731; // WHO: length (lying) below 731 days, height (standing) from 731 days
  const LIE_STAND_CM = 0.7;       // WHO: standing height is on average 0.7 cm less than lying length

  /** L, M, S for an age in days: WHO's monthly value, straight-line between whole months. */
  function lmsAt(table, days, firstMonth) {
    const m = days / DAYS_PER_MONTH - (firstMonth || 0);
    const i = Math.max(0, Math.min(table.length - 2, Math.floor(m)));
    const t = Math.max(0, Math.min(1, m - i));
    const a = table[i], b = table[i + 1];
    return { l: a.l + (b.l - a.l) * t, m: a.m + (b.m - a.m) * t, s: a.s + (b.s - a.s) * t };
  }

  /** The measurement at z standard deviations (the LMS curve): M (1 + L S z)^(1/L). */
  function valueAt(p, z) {
    if (Math.abs(p.l) < 1e-12) return p.m * Math.exp(p.s * z);
    return p.m * Math.pow(1 + p.l * p.s * z, 1 / p.l);
  }

  /** LMS z-score: ((X / M)^L - 1) / (L S). */
  function lmsZ(p, x) {
    if (Math.abs(p.l) < 1e-12) return Math.log(x / p.m) / p.s;
    return (Math.pow(x / p.m, p.l) - 1) / (p.l * p.s);
  }

  /**
   * WHO z-score for weight-for-age. Beyond +/-3 SD WHO measures the distance in units of the
   * gap between the 2 and 3 SD curves (the "restricted application of the LMS method"), so a
   * skewed tail cannot stretch the score.
   */
  function weightZ(p, x) {
    const z = lmsZ(p, x);
    if (z > 3) { const sd3 = valueAt(p, 3), sd2 = valueAt(p, 2); return 3 + (x - sd3) / (sd3 - sd2); }
    if (z < -3) { const sd3 = valueAt(p, -3), sd2 = valueAt(p, -2); return -3 + (x - sd3) / (sd2 - sd3); }
    return z;
  }

  /** Standard normal cumulative probability (Hart's double-precision algorithm as given by West, 2005). */
  function normalCdf(z) {
    const x = Math.abs(z);
    let c = 0;
    if (x <= 37) {
      const e = Math.exp(-x * x / 2);
      if (x < 7.07106781186547) {
        let b = 3.52624965998911e-02 * x + 0.700383064443688;
        b = b * x + 6.37396220353165; b = b * x + 33.912866078383; b = b * x + 112.079291497871;
        b = b * x + 221.213596169931; b = b * x + 220.206867912376;
        c = e * b;
        b = 8.83883476483184e-02 * x + 1.75566716318264;
        b = b * x + 16.064177579207; b = b * x + 86.7807322029461; b = b * x + 296.564248779674;
        b = b * x + 637.333633378831; b = b * x + 793.826512519948; b = b * x + 440.413735824752;
        c = c / b;
      } else {
        let b = x + 0.65; b = x + 4 / b; b = x + 3 / b; b = x + 2 / b; b = x + 1 / b;
        c = e / b / 2.506628274631;
      }
    }
    return z > 0 ? 1 - c : c;
  }

  function percentileText(z) {
    const p = normalCdf(z) * 100;
    if (p < 0.1) return 'below the 0.1st percentile';
    if (p > 99.9) return 'above the 99.9th percentile';
    const r = L.round(p, p < 1 || p > 99 ? 1 : 0);
    const n = Math.round(r) === r ? String(r) : L.fmt(r, 1);
    const last = Math.round(r) === r && !(r % 100 >= 11 && r % 100 <= 13) ? r % 10 : -1;
    return n + (last === 1 ? 'st' : last === 2 ? 'nd' : last === 3 ? 'rd' : 'th') + ' percentile';
  }

  const fmtZ = z => { const r = L.round(z, 2); return r === 0 ? '0.00' : (r < 0 ? '−' : '+') + L.fmt(Math.abs(r), 2); };

  function weightCategory(z) {
    if (z < -3) return 'Severely underweight (below −3 SD). Please see a doctor or health worker soon.';
    if (z < -2) return 'Underweight (below −2 SD). Please see a doctor or health worker.';
    if (z > 2) return 'Above +2 SD. WHO does not judge overweight from weight-for-age; ask a health worker to check weight-for-length/height.';
    return 'Within the usual range (−2 SD to +2 SD).';
  }

  function heightCategory(z) {
    if (z < -3) return 'Severely stunted (below −3 SD). Please see a doctor or health worker.';
    if (z < -2) return 'Stunted, short for age (below −2 SD). Please see a doctor or health worker.';
    if (z > 3) return 'Very tall (above +3 SD). Rarely a problem, but mention it to your doctor.';
    return 'Within the usual range (−2 SD to +3 SD).';
  }

  /** A blank optional field is "not measured"; anything typed must be a real number in range. */
  function optionalMeasure(value, label, min, max, hint) {
    if (value === undefined || value === null || String(value).trim() === '') return null;
    const x = L.num(value, label);
    if (x < min || x > max) L.fail(`${label} must be between ${min} and ${max}. ${hint}`);
    return x;
  }

  const PCT = [['3rd percentile', -1.880794], ['15th percentile', -1.036433], ['50th percentile (median)', 0], ['85th percentile', 1.036433], ['97th percentile', 1.880794]];
  const SDS = [['−3 SD', -3], ['−2 SD (WHO cut-off)', -2], ['+2 SD', 2], ['+3 SD', 3]];

  /**
   * Everything the app shows. sex 'boy' | 'girl', days of age (0 to 1826), weight kg or null,
   * length/height cm or null, how it was measured 'lying' | 'standing'.
   */
  function assess(sex, days, weight, height, method) {
    const t = L.choice(TABLES, sex, 'sex');
    if (!Number.isInteger(days) || days < 0) L.fail('The measurement date must be on or after the date of birth.');
    if (days > MAX_DAYS) L.fail('These WHO standards cover birth to 5 years (60 months). For older children use the WHO 2007 growth reference for 5 to 19 years.');
    L.choice({ lying: 1, standing: 1 }, method, 'way the child was measured');
    const standingTable = days >= STANDING_FROM_DAYS;
    const out = { days, months: days / DAYS_PER_MONTH, standingTable };
    out.wfa = lmsAt(t.wfa, days);
    out.lh = standingTable ? lmsAt(t.height, days, 24) : lmsAt(t.length, days);
    if (weight !== null) {
      out.weight = weight;
      out.weightZ = weightZ(out.wfa, weight);
    }
    if (height !== null) {
      let adj = 0;
      if (!standingTable && method === 'standing') adj = LIE_STAND_CM;
      if (standingTable && method === 'lying') adj = -LIE_STAND_CM;
      out.heightMeasured = height;
      out.heightUsed = L.round(height + adj, 4);
      out.heightAdj = adj;
      out.heightZ = lmsZ(out.lh, out.heightUsed); // L = 1, so this is (X - M) / (M S)
    }
    return out;
  }

  const spec = {
    inputs: [
      { id: 'sex', label: 'Sex', type: 'select', value: 'girl', options: [{ value: 'girl', label: 'Girl' }, { value: 'boy', label: 'Boy' }] },
      { id: 'dob', label: 'Date of birth', type: 'date', value: '2024-06-15' },
      { id: 'date', label: 'Date measured', type: 'date', value: '2026-12-15' },
      { id: 'weight', label: 'Weight (kg)', type: 'number', value: '12.4', placeholder: 'e.g. 12.4', help: 'In kilograms, like 3.2 or 12.4. Leave blank if not weighed.' },
      { id: 'height', label: 'Length or height (cm)', type: 'number', value: '88.5', placeholder: 'e.g. 88.5', help: 'In centimetres. Leave blank if not measured.' },
      { id: 'method', label: 'How was the length/height measured?', type: 'select', value: 'standing', options: [{ value: 'lying', label: 'Lying down (length board)' }, { value: 'standing', label: 'Standing up (height)' }],
        help: 'WHO: measure lying down before age 2 and standing from age 2.' }
    ],
    compute(v) {
      const sex = v.sex === undefined || v.sex === '' ? 'girl' : v.sex;
      L.choice({ girl: 1, boy: 1 }, sex, 'sex');
      const dob = L.parseDate(v.dob, 'date of birth', { minYear: 1900, maxYear: 2200 });
      const when = L.parseDate(v.date, 'date measured', { minYear: 1900, maxYear: 2200 });
      if (when < dob) L.fail('The date measured is before the date of birth. Check both dates.');
      const weight = optionalMeasure(v.weight, 'Weight', 0.5, 60, 'Write kilograms, like 3.2 (not 3200 grams).');
      const height = optionalMeasure(v.height, 'Length or height', 35, 140, 'Write centimetres, like 85 (not 0.85 metres).');
      if (weight === null && height === null) L.fail('Enter the weight, the length/height, or both.');
      const method = v.method === undefined || v.method === '' ? 'standing' : v.method;
      const r = assess(sex, L.daysBetween(dob, when), weight, height, method);
      const age = L.ymdDiff(dob, when);
      const who = sex === 'boy' ? 'boys' : 'girls';
      const items = [
        { label: 'Age when measured', value: `${age.years} y ${age.months} m ${age.days} d (${L.fmt(r.days, 0)} days, ${L.fmt(r.months, 1)} months)` }
      ];
      const notes = [];
      const bars = [];
      if (r.weight !== undefined) {
        items.push({ label: 'Weight-for-age', value: `${L.fmtSmart(r.weight, 3)} kg: ${percentileText(r.weightZ)}, z = ${fmtZ(r.weightZ)}` });
        items.push({ label: 'Weight result', value: weightCategory(r.weightZ) });
        bars.push({ label: 'Weight percentile', value: Math.max(0.1, normalCdf(r.weightZ) * 100), max: 100, display: percentileText(r.weightZ) });
        if (r.weightZ < -6 || r.weightZ > 5) notes.push('The weight is far outside WHO\'s plausible range for this age (z below −6 or above +5): please check the weight and the dates for a typing mistake.');
      }
      if (r.heightUsed !== undefined) {
        const what = r.standingTable ? 'Height-for-age' : 'Length-for-age';
        const adjText = r.heightAdj > 0 ? ` (measured standing: ${L.fmtSmart(r.heightMeasured, 2)} + 0.7 = ${L.fmtSmart(r.heightUsed, 2)} cm used as lying length)`
          : r.heightAdj < 0 ? ` (measured lying: ${L.fmtSmart(r.heightMeasured, 2)} − 0.7 = ${L.fmtSmart(r.heightUsed, 2)} cm used as standing height)` : '';
        items.push({ label: what, value: `${L.fmtSmart(r.heightMeasured, 2)} cm${adjText}: ${percentileText(r.heightZ)}, z = ${fmtZ(r.heightZ)}` });
        items.push({ label: what.replace('-for-age', '') + ' result', value: heightCategory(r.heightZ) });
        bars.push({ label: r.standingTable ? 'Height percentile' : 'Length percentile', value: Math.max(0.1, normalCdf(r.heightZ) * 100), max: 100, display: percentileText(r.heightZ) });
        if (r.heightZ < -6 || r.heightZ > 6) notes.push('The length/height is far outside WHO\'s plausible range for this age (z beyond ±6): please check it and the dates for a typing mistake.');
      }
      items.push({ label: `WHO median for ${who} of this age`, value: `${L.fmt(r.wfa.m, 1)} kg, ${L.fmt(r.lh.m, 1)} cm ${r.standingTable ? 'standing height' : 'lying length'}` });
      const lhCol = r.standingTable ? 'Height, standing (cm)' : 'Length, lying (cm)';
      const tableRows = [SDS[0], SDS[1], PCT[0], PCT[1], PCT[2], PCT[3], PCT[4], SDS[2], SDS[3]]
        .map(([name, z]) => [name, L.fmt(valueAt(r.wfa, z), 1), L.fmt(valueAt(r.lh, z), 1)]);
      if (r.weight !== undefined || r.heightUsed !== undefined) {
        tableRows.push(['This child', r.weight !== undefined ? L.fmtSmart(r.weight, 3) : '—', r.heightUsed !== undefined ? L.fmtSmart(r.heightUsed, 2) : '—']);
      }
      notes.push(`Compared with the WHO Child Growth Standards (2006) for ${who}, birth to 5 years: weight-for-age and length/height-for-age tables, LMS method z = ((X / M)^L − 1) / (L × S), with WHO's rule for weight beyond ±3 SD. Ages between whole months use straight-line steps between WHO's monthly L, M, S values (WHO's daily tables can differ in the second decimal of z).`);
      notes.push('WHO measures lying length before age 2 (731 days) and standing height from age 2; standing height is about 0.7 cm less than lying length, so 0.7 cm is added or taken off when the child was measured the other way.');
      notes.push('For a baby born early, doctors often use corrected age (from the due date) until age 2: enter the due date as the date of birth to see that.');
      notes.push('Weight-for-length/height and BMI-for-age are not included in this version, so this tool cannot say whether a child is thin or overweight for their height.');
      notes.push('This is not a diagnosis. One measurement can mislead; a child\'s growth is judged over several visits. See a doctor or health worker about any concern.');
      return {
        items,
        bars,
        table: { caption: `WHO reference values for ${who} at ${L.fmt(r.months, 1)} months`, columns: ['Line', 'Weight (kg)', lhCol], rows: tableRows },
        note: notes.join(' ')
      };
    }
  };
  return { meta, spec, TABLES, lmsAt, valueAt, lmsZ, weightZ, normalCdf, percentileText, assess, DAYS_PER_MONTH };
});
