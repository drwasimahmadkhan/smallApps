(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'percentage-to-cgpa-converter', name: 'Percentage to CGPA Converter', tagline: 'Convert between marks percentage and CGPA',
    features: ['Both directions: percentage to CGPA and CGPA to percentage', 'Proportional formula on a 4, 5 or 10 point scale', 'CBSE formula (CGPA x 9.5) for 10-point CGPAs', 'Your own university\'s formula: % = a x CGPA + b', 'Table of equivalents across the scale'] };

  const blank = x => x === undefined || x === null || String(x).trim() === '';
  const DEC = /^[+-]?(?:\d+)?(?:\.\d*)?$/;
  function num(value, label, opts) {
    const s = String(value === undefined || value === null ? '' : value).trim().replace(/%$/, '').trim();
    if (s === '') L.fail(`Enter a number for ${label}.`);
    if (!DEC.test(s) || !/\d/.test(s)) L.fail(`Enter a valid number for ${label} (like 3.2 or 78.5).`);
    const n = L.num(s, label, opts);
    return n === 0 ? 0 : n;
  }

  /** Returns {toPct(cgpa), toCgpa(pct), formula} for a method. */
  function formula(method, scale, a, b) {
    if (method === 'linear') return { toPct: c => c / scale * 100, toCgpa: p => p / 100 * scale, text: `% = CGPA ÷ ${scale} × 100` };
    if (method === 'cbse') {
      if (scale !== 10) L.fail('The CBSE formula is for the 10-point scale. Choose "Out of 10" or another method.');
      return { toPct: c => c * 9.5, toCgpa: p => p / 9.5, text: '% = CGPA × 9.5 (CBSE)' };
    }
    if (method === 'custom') return { toPct: c => a * c + b, toCgpa: p => (p - b) / a, text: `% = ${L.fmtSmart(a, 4)} × CGPA ${b < 0 ? '−' : '+'} ${L.fmtSmart(Math.abs(b), 4)}` };
    return L.fail('Choose a conversion method.');
  }

  const spec = {
    inputs: [
      { id: 'direction', label: 'Convert', type: 'select', value: 'c2p', options: [{ value: 'c2p', label: 'CGPA to percentage' }, { value: 'p2c', label: 'Percentage to CGPA' }] },
      { id: 'value', label: 'Your CGPA or percentage', type: 'number', value: '3.2' },
      { id: 'scale', label: 'CGPA scale', type: 'select', value: '4', options: [{ value: '4', label: 'Out of 4' }, { value: '5', label: 'Out of 5' }, { value: '10', label: 'Out of 10' }] },
      { id: 'method', label: 'Formula', type: 'select', value: 'linear', options: [
        { value: 'linear', label: 'Proportional: CGPA ÷ scale × 100' },
        { value: 'cbse', label: 'CBSE (10-point): CGPA × 9.5' },
        { value: 'custom', label: 'My university: % = a × CGPA + b' }] },
      { id: 'a', label: 'a (custom formula only)', type: 'number', value: '7.1', help: 'The 7.1 and 11 shown are example values only. Enter the a and b your university or transcript gives.' },
      { id: 'b', label: 'b (custom formula only)', type: 'number', value: '11' }
    ],
    compute(v) {
      const scaleS = String(v.scale || '4');
      if (!['4', '5', '10'].includes(scaleS)) L.fail('Choose a CGPA scale.');
      const scale = Number(scaleS);
      const method = String(v.method || 'linear');
      const dir = String(v.direction || 'c2p');
      if (dir !== 'c2p' && dir !== 'p2c') L.fail('Choose which way to convert.');
      let a = 0, b = 0;
      if (method === 'custom') {
        a = num(v.a, 'a', { positive: true, max: 100 });
        b = blank(v.b) ? 0 : num(v.b, 'b', { min: -100, max: 100 });
      }
      const F = formula(method, scale, a, b);
      const f2 = x => L.fmt(L.round(x, 2));
      let items;
      if (dir === 'c2p') {
        const c = num(v.value, 'CGPA', { min: 0, max: scale });
        const p = F.toPct(c);
        if (p < 0 || p > 100 + 1e-9) L.fail(`This formula turns a CGPA of ${L.fmtSmart(c, 4)} into ${f2(p)}%, outside 0 to 100%. Check the formula's a and b.`);
        items = [{ label: 'Percentage', value: f2(p) + '%' }, { label: 'From CGPA', value: `${L.fmtSmart(c, 4)} / ${scale}` }];
      } else {
        const p = num(v.value, 'Percentage', { min: 0, max: 100 });
        const c = F.toCgpa(p);
        if (c < -1e-9) L.fail(`Under this formula ${L.fmtSmart(p, 4)}% is below a CGPA of 0. The lowest percentage it covers is ${f2(F.toPct(0))}%.`);
        if (c > scale + 1e-9) L.fail(`Under this formula ${L.fmtSmart(p, 4)}% would be a CGPA of ${f2(c)}, above the ${scale}-point maximum. The highest percentage it covers is ${f2(F.toPct(scale))}%.`);
        items = [{ label: 'CGPA', value: `${f2(Math.max(0, c))} / ${scale}` }, { label: 'From percentage', value: L.fmtSmart(p, 4) + '%' }];
      }
      items.push({ label: 'Formula', value: F.text }, { label: 'Range this formula covers', value: `CGPA 0 = ${f2(F.toPct(0))}%, CGPA ${scale} = ${f2(F.toPct(scale))}%` });
      const step = scale === 10 ? 1 : 0.5, rows = [];
      for (let c = 0; c <= scale + 1e-9; c += step) {
        const p = F.toPct(c);
        rows.push([L.fmt(c, scale === 10 ? 0 : 1), p < 0 || p > 100 + 1e-9 ? 'outside 0-100%' : f2(p) + '%']);
      }
      return {
        items,
        table: { caption: 'Equivalents under this formula', columns: ['CGPA', 'Percentage'], rows },
        note: 'There is no single official conversion: each university or board sets its own. Pakistani universities, for example, often use a grade table rather than a formula. Use the formula on your transcript or the admission office\'s guidance when it matters.'
      };
    }
  };
  return { meta, spec, formula };
});
