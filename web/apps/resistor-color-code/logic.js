(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'resistor-color-code', name: 'Resistor Color Code', tagline: 'Resistance value from bands',
    features: ['4, 5 and 6 band resistors', 'Value, tolerance and the lowest and highest real value', 'Tells you if it is a standard E12, E24 or E96 value', 'Works backwards too: the colours for a value like 4.7k'] };

  // IEC 60062 colour code.
  const COLOURS = ['black', 'brown', 'red', 'orange', 'yellow', 'green', 'blue', 'violet', 'grey', 'white', 'gold', 'silver'];
  const NAME = { black: 'Black', brown: 'Brown', red: 'Red', orange: 'Orange', yellow: 'Yellow', green: 'Green', blue: 'Blue', violet: 'Violet', grey: 'Grey', white: 'White', gold: 'Gold', silver: 'Silver', none: 'No band' };
  const DIGIT = { black: 0, brown: 1, red: 2, orange: 3, yellow: 4, green: 5, blue: 6, violet: 7, grey: 8, white: 9 };
  const MULT = { black: 0, brown: 1, red: 2, orange: 3, yellow: 4, green: 5, blue: 6, violet: 7, grey: 8, white: 9, gold: -1, silver: -2 }; // power of ten
  const TOL = { brown: 1, red: 2, orange: 0.05, yellow: 0.02, green: 0.5, blue: 0.25, violet: 0.1, gold: 5, silver: 10, none: 20 }; // ± %
  const TEMPCO = { black: 250, brown: 100, red: 50, orange: 15, yellow: 25, green: 20, blue: 10, violet: 5, grey: 1 }; // ppm per °C

  const E12 = [10, 12, 15, 18, 22, 27, 33, 39, 47, 56, 68, 82];
  const E24 = [10, 11, 12, 13, 15, 16, 18, 20, 22, 24, 27, 30, 33, 36, 39, 43, 47, 51, 56, 62, 68, 75, 82, 91];
  const E96 = [100, 102, 105, 107, 110, 113, 115, 118, 121, 124, 127, 130, 133, 137, 140, 143, 147, 150, 154, 158, 162, 165, 169, 174, 178, 182, 187, 191, 196,
    200, 205, 210, 215, 221, 226, 232, 237, 243, 249, 255, 261, 267, 274, 280, 287, 294, 301, 309, 316, 324, 332, 340, 348, 357, 365, 374, 383, 392,
    402, 412, 422, 432, 442, 453, 464, 475, 487, 499, 511, 523, 536, 549, 562, 576, 590, 604, 619, 634, 649, 665, 681, 698, 715, 732, 750, 768, 787,
    806, 825, 845, 866, 887, 909, 931, 953, 976];

  /** Significant digits as an integer and power of ten: 4700 -> { sig: 47, exp: 2 } with `digits` figures. */
  function split(ohms, digits) {
    let exp = Math.floor(Math.log10(ohms)) - (digits - 1);
    let sig = Math.round(ohms / Math.pow(10, exp));
    if (sig >= Math.pow(10, digits)) { sig = Math.round(sig / 10); exp++; }
    return { sig, exp };
  }

  /** Which standard series a value belongs to, from the most common to the finest. */
  function series(ohms) {
    const two = split(ohms, 2).sig, three = split(ohms, 3).sig;
    const exact = (d, s) => Math.abs(split(ohms, d).sig * Math.pow(10, split(ohms, d).exp) - ohms) <= ohms * 1e-9 && s.includes(d === 2 ? two : three);
    if (exact(2, E12)) return 'E12 (the most common values, also in E24)';
    if (exact(2, E24)) return 'E24 (5% values)';
    if (exact(3, E96)) return 'E96 (1% values)';
    return 'Not a standard E12, E24 or E96 value';
  }

  /** "4.7 kΩ" */
  function ohmsText(x) {
    const [f, p] = x >= 1e9 ? [1e9, 'G'] : x >= 1e6 ? [1e6, 'M'] : x >= 1e3 ? [1e3, 'k'] : [1, ''];
    return L.fmtSmart(Number((x / f).toPrecision(6)), 6) + ' ' + p + 'Ω';
  }

  /** Read band colours: digits, multiplier, tolerance and (6 bands) temperature coefficient. */
  function decode(bands, b) {
    const n = L.choice({ 4: 2, 5: 3, 6: 3 }, String(bands), 'number of bands');
    const ds = [b.d1, b.d2, b.d3].slice(0, n).map((c, i) => L.choice(DIGIT, c, `colour for digit ${i + 1} (gold, silver and none are not digits)`));
    const exp = L.choice(MULT, b.mult, 'multiplier colour');
    const tol = L.choice(TOL, b.tol, 'tolerance colour');
    const tempco = String(bands) === '6' ? L.choice(TEMPCO, b.temp, 'temperature coefficient colour') : null;
    const sig = ds.reduce((a, d) => a * 10 + d, 0);
    return { ohms: Number((sig * Math.pow(10, exp)).toPrecision(12)), tol, tempco, sig, exp };
  }

  /** Read "4.7k", "4k7", "220R", "1M", "0.47" as ohms. */
  function parseOhms(text) {
    let s = String(text === undefined || text === null ? '' : text).trim().replace(/\s*(Ω|ohms?)$/i, '');
    const code = /^(\d+)([RrkKM])(\d+)$/.exec(s);
    let x;
    if (code) {
      const f = { r: 1, R: 1, k: 1e3, K: 1e3, M: 1e6 }[code[2]];
      x = Number(code[1] + '.' + code[3]) * f;
    } else {
      const m = /^(.*\d\.?)\s*([RrkKMG])$/.exec(s);
      x = m ? L.num(m[1], 'Resistance') * { r: 1, R: 1, k: 1e3, K: 1e3, M: 1e6, G: 1e9 }[m[2]] : L.num(s, 'Resistance');
    }
    if (!(x >= 0.1)) L.fail('Resistance must be at least 0.1 Ω (the smallest value the colour code can show with two digits).');
    if (x > 99.9e9) L.fail('Resistance must be at most 99.9 GΩ.');
    return x;
  }

  /** Colours for a value with 2 (4-band) or 3 (5-band) significant figures. */
  function encode(ohms, bands) {
    const digits = L.choice({ 4: 2, 5: 3, 6: 3 }, String(bands), 'number of bands');
    const { sig, exp } = split(ohms, digits);
    if (Math.abs(sig * Math.pow(10, exp) - ohms) > ohms * 1e-9) L.fail(`${ohmsText(ohms)} needs more than ${digits} significant figures. ${digits === 2 ? 'Use 5 bands, or round it to a standard value.' : 'Round it to a standard value.'}`);
    if (exp < -2 || exp > 9) L.fail('That value is outside what the colour code can show.');
    const ds = String(sig).padStart(digits, '0').split('').map(Number);
    return ds.map(d => COLOURS[d]).concat([COLOURS.find(c => MULT[c] === exp)]);
  }

  const colourOpts = keys => keys.map(k => ({ value: k, label: NAME[k] }));
  const spec = {
    inputs: [
      { id: 'mode', label: 'I want', type: 'select', value: 'read', options: [{ value: 'read', label: 'The value from the colours' }, { value: 'find', label: 'The colours for a value' }] },
      { id: 'bands', label: 'Number of bands', type: 'select', value: '4', options: [{ value: '4', label: '4 bands' }, { value: '5', label: '5 bands' }, { value: '6', label: '6 bands' }] },
      { id: 'd1', label: 'Band 1 (first digit)', type: 'select', value: 'yellow', options: colourOpts(Object.keys(DIGIT)) },
      { id: 'd2', label: 'Band 2 (second digit)', type: 'select', value: 'violet', options: colourOpts(Object.keys(DIGIT)) },
      { id: 'd3', label: 'Third digit (5 and 6 bands only)', type: 'select', value: 'black', options: colourOpts(Object.keys(DIGIT)) },
      { id: 'mult', label: 'Multiplier band', type: 'select', value: 'red', options: colourOpts(Object.keys(MULT)) },
      { id: 'tol', label: 'Tolerance band', type: 'select', value: 'gold', options: colourOpts(Object.keys(TOL)) },
      { id: 'temp', label: 'Temperature band (6 bands only)', type: 'select', value: 'brown', options: colourOpts(Object.keys(TEMPCO)) },
      { id: 'value', label: 'Value to find colours for (ohms)', type: 'text', value: '4.7k', placeholder: 'e.g. 220, 4.7k, 4k7 or 1M', help: 'Used when "I want" is the colours for a value. k = thousand, M = million.' }
    ],
    compute(v) {
      L.choice({ read: 1, find: 1 }, v.mode, 'option for what you want');
      const bands = String(v.bands);
      let d, colours;
      if (v.mode === 'find') {
        const ohms = parseOhms(v.value);
        const tol = L.choice(TOL, v.tol, 'tolerance colour');
        colours = encode(ohms, bands).concat([v.tol]);
        const tempco = bands === '6' ? L.choice(TEMPCO, v.temp, 'temperature coefficient colour') : null;
        if (tempco !== null) colours.push(v.temp);
        d = { ohms, tol, tempco };
      } else {
        d = decode(bands, v);
        colours = (bands === '4' ? [v.d1, v.d2] : [v.d1, v.d2, v.d3]).concat([v.mult, v.tol]).concat(bands === '6' ? [v.temp] : []);
      }
      const lo = d.ohms * (1 - d.tol / 100), hi = d.ohms * (1 + d.tol / 100);
      const items = [
        { label: 'Resistance', value: ohmsText(d.ohms) + ` ±${L.fmtSmart(d.tol)}%`, highlight: true },
        { label: 'Colours', value: colours.filter(c => c !== 'none').map(c => NAME[c]).join(', ') + (v.tol === 'none' ? ' (no tolerance band)' : '') },
        { label: 'Real value between', value: d.ohms === 0 ? '0 Ω (a zero-ohm link)' : `${ohmsText(lo)} and ${ohmsText(hi)}` },
        { label: 'Standard series', value: d.ohms === 0 ? 'Zero-ohm link' : series(d.ohms) }
      ];
      if (d.tempco !== null) items.push({ label: 'Temperature drift', value: `${d.tempco} ppm/°C (${ohmsText(d.ohms * d.tempco * 1e-6 * 10)} per 10 °C)` });
      const roles = (bands === '4' ? ['Digit 1', 'Digit 2'] : ['Digit 1', 'Digit 2', 'Digit 3']).concat(['Multiplier', 'Tolerance']).concat(bands === '6' ? ['Temperature'] : []);
      const meaning = (role, c) => role.startsWith('Digit') ? String(DIGIT[c]) : role === 'Multiplier' ? '× ' + L.fmtSmart(Math.pow(10, MULT[c]), 2) : role === 'Tolerance' ? `±${TOL[c]}%` : `${TEMPCO[c]} ppm/°C`;
      return {
        items,
        table: { caption: 'Band by band', columns: ['Band', 'Colour', 'Means'], rows: roles.map((role, i) => [role, NAME[colours[i]], meaning(role, colours[i])]) },
        note: 'Read from the end with the bands bunched together; the tolerance band (often gold or brown) is usually set apart. A single black band is a zero-ohm link. Check a doubtful resistor with a multimeter.'
      };
    }
  };
  return { meta, spec, decode, encode, parseOhms, series, ohmsText };
});
