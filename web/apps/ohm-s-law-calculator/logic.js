(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'ohm-s-law-calculator', name: "Ohm's Law Calculator", tagline: 'Voltage, current, resistance and power',
    features: ['Type any two of volts, amps, ohms and watts', 'Understands 4.7k, 20mA, 2M2 and 100R', 'Answers with sensible units (mA, kΩ)', 'Suggests a safe resistor wattage'] };

  const PREFIX = { p: 1e-12, n: 1e-9, u: 1e-6, 'µ': 1e-6, m: 1e-3, k: 1e3, K: 1e3, M: 1e6, G: 1e9 };
  const FIELDS = {
    v: { label: 'Voltage', unit: 'V', strip: /\s*(v|volts?)$/i },
    i: { label: 'Current', unit: 'A', strip: /\s*(a|amps?|amperes?)$/i },
    r: { label: 'Resistance', unit: 'Ω', strip: /\s*(Ω|ohms?)$/i },
    p: { label: 'Power', unit: 'W', strip: /\s*(w|watts?)$/i }
  };
  const RATINGS = [0.125, 0.25, 0.5, 1, 2, 3, 5, 10, 25, 50, 100];

  /** Read "4.7k", "20 mA", "2M2", "100R" or "1e3"; null when blank. */
  function parseValue(text, key) {
    const f = FIELDS[key];
    let s = String(text === undefined || text === null ? '' : text).trim();
    if (s === '') return null;
    let x;
    const code = /^(\d+)([RkKM])(\d+)$/.exec(s); // resistor code: 4k7 = 4.7k, 2M2 = 2.2M, 4R7 = 4.7
    if (code && key === 'r') x = Number(code[1] + '.' + code[3]) * (code[2] === 'R' ? 1 : PREFIX[code[2]]);
    else {
      s = s.replace(f.strip, '').trim();
      if (key === 'r') s = s.replace(/R$/, '').trim();
      const m = /^(.*\d\.?)\s*([pnuµmkKMG])$/.exec(s);
      x = m ? L.num(m[1], f.label) * PREFIX[m[2]] : L.num(s, f.label);
    }
    if (!(x > 0)) L.fail(`${f.label} must be greater than 0.`);
    if (x > 1e12 || x < 1e-12) L.fail(`${f.label} must be between 1 pico and 1 tera (10⁻¹² to 10¹²).`);
    return x;
  }

  /** The other two values from any two of v, i, r, p. */
  function solve(g) {
    const has = Object.keys(FIELDS).filter(k => g[k] !== null && g[k] !== undefined);
    if (has.length !== 2) L.fail(`Fill in exactly two of voltage, current, resistance and power (you filled in ${has.length}).`);
    const { v, i, r, p } = g, pair = has.join('');
    const out = {
      vi: () => ({ v, i, r: v / i, p: v * i, how: 'R = V ÷ I, P = V × I' }),
      vr: () => ({ v, r, i: v / r, p: v * v / r, how: 'I = V ÷ R, P = V² ÷ R' }),
      vp: () => ({ v, p, i: p / v, r: v * v / p, how: 'I = P ÷ V, R = V² ÷ P' }),
      ir: () => ({ i, r, v: i * r, p: i * i * r, how: 'V = I × R, P = I² × R' }),
      ip: () => ({ i, p, v: p / i, r: p / (i * i), how: 'V = P ÷ I, R = P ÷ I²' }),
      rp: () => ({ r, p, v: Math.sqrt(p * r), i: Math.sqrt(p / r), how: 'V = √(P × R), I = √(P ÷ R)' })
    }[pair]();
    for (const k of ['v', 'i', 'r', 'p']) if (!Number.isFinite(out[k]) || out[k] > 1e18 || out[k] < 1e-18) L.fail('Those two values give a result too large or too small to show. Please check them.');
    return out;
  }

  const SI = [[1e9, 'G'], [1e6, 'M'], [1e3, 'k'], [1, ''], [1e-3, 'm'], [1e-6, 'µ'], [1e-9, 'n'], [1e-12, 'p']];
  /** 4 significant figures with an SI prefix: 0.002553 A -> "2.553 mA". */
  function si(x, unit) {
    const p = SI.find(([f]) => x >= f * 0.99999995) || SI[SI.length - 1];
    if (x >= 1e12) return L.fmtSmart(Number((x / 1e9).toPrecision(4)), 3) + ' G' + unit;
    return L.fmtSmart(Number((x / p[0]).toPrecision(4)), 6) + ' ' + p[1] + unit;
  }

  const spec = {
    inputs: [
      { id: 'v', label: 'Voltage (V)', type: 'text', value: '12', placeholder: 'e.g. 12 or 230' },
      { id: 'i', label: 'Current (A)', type: 'text', value: '', placeholder: 'e.g. 2 or 20mA' },
      { id: 'r', label: 'Resistance (Ω)', type: 'text', value: '4.7k', placeholder: 'e.g. 220, 4.7k or 4k7' },
      { id: 'p', label: 'Power (W)', type: 'text', value: '', placeholder: 'e.g. 60 or 500mW' }
    ],
    compute(v) {
      const g = {};
      for (const k of Object.keys(FIELDS)) g[k] = parseValue(v[k], k);
      const s = solve(g);
      const rating = RATINGS.find(w => w >= 2 * s.p);
      return {
        items: [
          { label: 'Voltage', value: si(s.v, 'V'), highlight: g.v === null },
          { label: 'Current', value: si(s.i, 'A'), highlight: g.i === null },
          { label: 'Resistance', value: si(s.r, 'Ω'), highlight: g.r === null },
          { label: 'Power', value: si(s.p, 'W'), highlight: g.p === null },
          { label: 'Worked out with', value: s.how },
          { label: 'Resistor wattage (2x margin)', value: rating ? (rating < 1 ? `${rating} W (1/${1 / rating} W)` : `${rating} W`) : 'more than 100 W: use a heater element or several resistors' }
        ],
        highlightFirst: false,
        note: 'For DC, or AC with a purely resistive load such as a heater or bulb. Motors and electronics draw differently on AC.'
      };
    }
  };
  return { meta, spec, parseValue, solve, si };
});
