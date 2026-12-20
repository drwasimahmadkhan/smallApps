(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'molar-mass-calculator', name: 'Molar Mass Calculator', tagline: 'Molar mass from a chemical formula',
    features: ['Brackets of any depth: Ca(OH)2, K4[Fe(CN)6]', 'Hydrates with a dot: CuSO4·5H2O or CuSO4.5H2O', 'Mass percent of each element', 'Grams to moles and moles to grams, with the number of particles'] };

  // Standard atomic weights (IUPAC, abridged to about 5 significant figures).
  // Elements marked * have no stable isotope: the value is the mass number of a long-lived isotope.
  const W = ('H 1.008,He 4.0026,Li 6.94,Be 9.0122,B 10.81,C 12.011,N 14.007,O 15.999,F 18.998,Ne 20.180,' +
    'Na 22.990,Mg 24.305,Al 26.982,Si 28.085,P 30.974,S 32.06,Cl 35.45,Ar 39.95,K 39.098,Ca 40.078,' +
    'Sc 44.956,Ti 47.867,V 50.942,Cr 51.996,Mn 54.938,Fe 55.845,Co 58.933,Ni 58.693,Cu 63.546,Zn 65.38,' +
    'Ga 69.723,Ge 72.630,As 74.922,Se 78.971,Br 79.904,Kr 83.798,Rb 85.468,Sr 87.62,Y 88.906,Zr 91.224,' +
    'Nb 92.906,Mo 95.95,Tc 98*,Ru 101.07,Rh 102.91,Pd 106.42,Ag 107.87,Cd 112.41,In 114.82,Sn 118.71,' +
    'Sb 121.76,Te 127.60,I 126.90,Xe 131.29,Cs 132.91,Ba 137.33,La 138.91,Ce 140.12,Pr 140.91,Nd 144.24,' +
    'Pm 145*,Sm 150.36,Eu 151.96,Gd 157.25,Tb 158.93,Dy 162.50,Ho 164.93,Er 167.26,Tm 168.93,Yb 173.05,' +
    'Lu 174.97,Hf 178.49,Ta 180.95,W 183.84,Re 186.21,Os 190.23,Ir 192.22,Pt 195.08,Au 196.97,Hg 200.59,' +
    'Tl 204.38,Pb 207.2,Bi 208.98,Po 209*,At 210*,Rn 222*,Fr 223*,Ra 226*,Ac 227*,Th 232.04,' +
    'Pa 231.04,U 238.03,Np 237*,Pu 244*,Am 243*,Cm 247*,Bk 247*,Cf 251*,Es 252*,Fm 257*,' +
    'Md 258*,No 259*,Lr 266*,Rf 267*,Db 268*,Sg 269*,Bh 270*,Hs 269*,Mt 278*,Ds 281*,' +
    'Rg 282*,Cn 285*,Nh 286*,Fl 289*,Mc 290*,Lv 293*,Ts 294*,Og 294*').split(',');
  const ELEMENTS = new Map(W.map(e => { const [s, m] = e.split(' '); return [s, { mass: parseFloat(m), synthetic: m.endsWith('*') }]; }));
  const AVOGADRO = 6.02214076e23; // exact since 2019

  /** Parse a formula into a Map of element -> atom count, in order of first appearance. */
  function parse(formula) {
    const s = String(formula === undefined || formula === null ? '' : formula).replace(/\s+/g, '');
    if (!s) L.fail('Enter a chemical formula, for example H2O or CuSO4·5H2O.');
    if (s.length > 200) L.fail('The formula is too long (at most 200 characters).');
    if (/[+\-^]/.test(s)) L.fail('Leave out charges (+, -, ^): the mass of the electrons is too small to matter here.');
    let i = 0;
    const OPEN = { '(': ')', '[': ']', '{': '}' };
    const readInt = () => { const m = /^\d+/.exec(s.slice(i)); if (!m) return null; i += m[0].length; if (m[0].length > 4 || +m[0] === 0) L.fail(`"${m[0]}" is not a sensible count (use 1 to 9999).`); return +m[0]; };
    const addInto = (into, from, k) => { for (const [e, c] of from) into.set(e, (into.get(e) || 0) + c * k); };
    function groups(close) {
      const out = new Map();
      let any = false;
      while (i < s.length) {
        const ch = s[i];
        if (Object.hasOwn(OPEN, ch)) {
          i++;
          const inner = groups(OPEN[ch]);
          if (s[i] !== OPEN[ch]) L.fail(`A "${ch}" is never closed with "${OPEN[ch]}".`);
          i++;
          addInto(out, inner, readInt() || 1); any = true;
        } else if (/[A-Z]/.test(ch)) {
          let sym = ch;
          if (/[a-z]/.test(s[i + 1] || '')) sym += s[i + 1];
          if (!ELEMENTS.has(sym)) L.fail(`"${sym}" is not an element symbol. Check the capitals: Co is cobalt, CO is carbon and oxygen.`);
          i += sym.length;
          addInto(out, new Map([[sym, 1]]), readInt() || 1); any = true;
        } else if (/[a-z]/.test(ch)) {
          L.fail(`"${ch}" at position ${i + 1}: element symbols start with a capital letter (Na, not na).`);
        } else if (ch === ')' || ch === ']' || ch === '}') {
          if (ch !== close) L.fail(`"${ch}" at position ${i + 1} does not match an opening bracket.`);
          break;
        } else if (/[·.*•]/.test(ch) || /\d/.test(ch)) {
          break;
        } else L.fail(`"${ch}" at position ${i + 1} is not part of a chemical formula.`);
      }
      if (!any) L.fail(close ? 'Empty brackets: put elements inside them.' : 'Missing element symbols in the formula.');
      return out;
    }
    const total = new Map();
    for (;;) {
      const k = readInt() || 1; // leading coefficient, as in the 5 of CuSO4·5H2O
      addInto(total, groups(null), k);
      if (i >= s.length) break;
      if (/[·.*•]/.test(s[i])) { i++; continue; }
      L.fail(`"${s[i]}" at position ${i + 1} is out of place.`);
    }
    for (const c of total.values()) if (c > 1e7) L.fail('That formula has too many atoms to be a real compound.');
    return total;
  }

  function molarMass(formula) {
    const counts = parse(formula);
    const parts = [...counts].map(([el, n]) => ({ el, n, mass: ELEMENTS.get(el).mass, synthetic: ELEMENTS.get(el).synthetic, sub: n * ELEMENTS.get(el).mass }));
    const total = parts.reduce((a, p) => a + p.sub, 0);
    return { total, parts };
  }

  const DEC = /^\+?(?:\d{1,3}(?:,\d{3})+|\d+)?(?:\.\d*)?$/;
  const spec = {
    inputs: [
      { id: 'formula', label: 'Chemical formula', type: 'text', value: 'CuSO4·5H2O', placeholder: 'H2O, Ca(OH)2, CuSO4.5H2O' },
      { id: 'amount', label: 'Amount (optional)', type: 'number', value: '10' },
      { id: 'unit', label: 'The amount is in', type: 'select', value: 'g', options: [{ value: 'g', label: 'grams (find moles)' }, { value: 'mol', label: 'moles (find grams)' }] }
    ],
    compute(v) {
      const unit = String(v.unit || 'g');
      if (unit !== 'g' && unit !== 'mol') L.fail('Choose grams or moles.');
      const r = molarMass(v.formula);
      const f3 = x => L.fmt(x, 3);
      const items = [{ label: 'Molar mass', value: `${f3(r.total)} g/mol` }];
      const as = String(v.amount === undefined || v.amount === null ? '' : v.amount).trim();
      if (as !== '') {
        if (!DEC.test(as) || !/\d/.test(as)) L.fail('Enter a valid number for the amount (like 25 or 0.5).');
        const a = L.num(as, 'Amount', { min: 0, max: 1e9 });
        const mol = unit === 'g' ? a / r.total : a;
        items.push(unit === 'g' ? { label: `Moles in ${L.fmtSmart(a, 6)} g`, value: L.fmtSmart(L.round(mol, 6), 6) + ' mol' } : { label: `Mass of ${L.fmtSmart(a, 6)} mol`, value: L.fmtSmart(L.round(a * r.total, 4), 4) + ' g' });
        items.push({ label: 'Number of formula units', value: mol === 0 ? '0' : (mol * AVOGADRO).toExponential(4).replace('e+', ' × 10^') });
      }
      items.push({ label: 'Elements', value: r.parts.map(p => p.el + (p.n > 1 ? p.n : '')).join(' ') });
      const syn = r.parts.filter(p => p.synthetic).map(p => p.el);
      return {
        items,
        table: { columns: ['Element', 'Atoms', 'Atomic mass', 'Mass (g/mol)', 'Mass %'], rows: r.parts.map(p => [p.el, p.n, L.fmtSmart(p.mass, 4) + (p.synthetic ? '*' : ''), f3(p.sub), L.pct(p.sub / r.total * 100, 2)]) },
        note: 'Uses IUPAC standard atomic weights rounded to about 5 significant figures, as in most textbooks.' + (syn.length ? ` * ${syn.join(', ')} has no stable isotope; the mass number of a long-lived isotope is used.` : '')
      };
    }
  };
  return { meta, spec, parse, molarMass, ELEMENTS };
});
