(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'periodic-table', name: 'Periodic Table', tagline: 'Search elements with key properties',
    features: ['All 118 elements: search by name, symbol, atomic number or family (for example "halogen" or "noble gas")',
      'Key facts: atomic mass, group, period, block, family, state at room temperature',
      'Electron configuration ([Ar] 3d6 4s2), electrons per shell and valence electrons',
      'Molar mass of a formula, with brackets and water of crystallisation: H2O, Ca(OH)2, CuSO4·5H2O',
      'Filter by family, by gases or liquids, or radioactive elements']
  };

  // Z order. Masses: IUPAC standard atomic weights (abridged); [n] = mass number of the longest-lived isotope.
  const DATA = ('H Hydrogen 1.008 nm|He Helium 4.0026 ng|Li Lithium 6.94 am|Be Beryllium 9.0122 ae|B Boron 10.81 md|C Carbon 12.011 nm|N Nitrogen 14.007 nm|O Oxygen 15.999 nm|F Fluorine 18.998 hg|Ne Neon 20.180 ng|' +
    'Na Sodium 22.990 am|Mg Magnesium 24.305 ae|Al Aluminium 26.982 pt|Si Silicon 28.085 md|P Phosphorus 30.974 nm|S Sulfur 32.06 nm|Cl Chlorine 35.45 hg|Ar Argon 39.95 ng|' +
    'K Potassium 39.098 am|Ca Calcium 40.078 ae|Sc Scandium 44.956 tm|Ti Titanium 47.867 tm|V Vanadium 50.942 tm|Cr Chromium 51.996 tm|Mn Manganese 54.938 tm|Fe Iron 55.845 tm|Co Cobalt 58.933 tm|Ni Nickel 58.693 tm|Cu Copper 63.546 tm|Zn Zinc 65.38 tm|' +
    'Ga Gallium 69.723 pt|Ge Germanium 72.630 md|As Arsenic 74.922 md|Se Selenium 78.971 nm|Br Bromine 79.904 hg|Kr Krypton 83.798 ng|' +
    'Rb Rubidium 85.468 am|Sr Strontium 87.62 ae|Y Yttrium 88.906 tm|Zr Zirconium 91.224 tm|Nb Niobium 92.906 tm|Mo Molybdenum 95.95 tm|Tc Technetium [97] tm|Ru Ruthenium 101.07 tm|Rh Rhodium 102.91 tm|Pd Palladium 106.42 tm|Ag Silver 107.87 tm|Cd Cadmium 112.41 tm|' +
    'In Indium 114.82 pt|Sn Tin 118.71 pt|Sb Antimony 121.76 md|Te Tellurium 127.60 md|I Iodine 126.90 hg|Xe Xenon 131.29 ng|' +
    'Cs Caesium 132.91 am|Ba Barium 137.33 ae|La Lanthanum 138.91 la|Ce Cerium 140.12 la|Pr Praseodymium 140.91 la|Nd Neodymium 144.24 la|Pm Promethium [145] la|Sm Samarium 150.36 la|Eu Europium 151.96 la|Gd Gadolinium 157.25 la|' +
    'Tb Terbium 158.93 la|Dy Dysprosium 162.50 la|Ho Holmium 164.93 la|Er Erbium 167.26 la|Tm Thulium 168.93 la|Yb Ytterbium 173.05 la|Lu Lutetium 174.97 la|' +
    'Hf Hafnium 178.49 tm|Ta Tantalum 180.95 tm|W Tungsten 183.84 tm|Re Rhenium 186.21 tm|Os Osmium 190.23 tm|Ir Iridium 192.22 tm|Pt Platinum 195.08 tm|Au Gold 196.97 tm|Hg Mercury 200.59 tm|' +
    'Tl Thallium 204.38 pt|Pb Lead 207.2 pt|Bi Bismuth 208.98 pt|Po Polonium [209] pt|At Astatine [210] hg|Rn Radon [222] ng|' +
    'Fr Francium [223] am|Ra Radium [226] ae|Ac Actinium [227] ac|Th Thorium 232.04 ac|Pa Protactinium 231.04 ac|U Uranium 238.03 ac|Np Neptunium [237] ac|Pu Plutonium [244] ac|Am Americium [243] ac|Cm Curium [247] ac|' +
    'Bk Berkelium [247] ac|Cf Californium [251] ac|Es Einsteinium [252] ac|Fm Fermium [257] ac|Md Mendelevium [258] ac|No Nobelium [259] ac|Lr Lawrencium [266] ac|' +
    'Rf Rutherfordium [267] tm|Db Dubnium [268] tm|Sg Seaborgium [269] tm|Bh Bohrium [270] tm|Hs Hassium [269] tm|Mt Meitnerium [278] un|Ds Darmstadtium [281] un|Rg Roentgenium [282] un|Cn Copernicium [285] un|' +
    'Nh Nihonium [286] un|Fl Flerovium [289] un|Mc Moscovium [290] un|Lv Livermorium [293] un|Ts Tennessine [294] un|Og Oganesson [294] un').split('|');

  const FAMILY = { am: 'Alkali metal', ae: 'Alkaline earth metal', tm: 'Transition metal', pt: 'Post-transition metal', md: 'Metalloid', nm: 'Reactive nonmetal',
    hg: 'Halogen', ng: 'Noble gas', la: 'Lanthanide', ac: 'Actinide', un: 'Unknown (superheavy, properties predicted)' };
  const GAS = new Set([1, 2, 7, 8, 9, 10, 17, 18, 36, 54, 86]), LIQUID = new Set([35, 80]);
  const ALIASES = { aluminum: 'Al', cesium: 'Cs', sulphur: 'S' };
  const NOBLE = [[86, 'Rn'], [54, 'Xe'], [36, 'Kr'], [18, 'Ar'], [10, 'Ne'], [2, 'He']];

  // Madelung (n + l) filling order, and the ground states that differ from it (NIST).
  const ORDER = ['1s', '2s', '2p', '3s', '3p', '4s', '3d', '4p', '5s', '4d', '5p', '6s', '4f', '5d', '6p', '7s', '5f', '6d', '7p'];
  const CAP = { s: 2, p: 6, d: 10, f: 14 };
  const EXCEPT = { 24: { '4s': 1, '3d': 5 }, 29: { '4s': 1, '3d': 10 }, 41: { '5s': 1, '4d': 4 }, 42: { '5s': 1, '4d': 5 }, 44: { '5s': 1, '4d': 7 }, 45: { '5s': 1, '4d': 8 },
    46: { '5s': 0, '4d': 10 }, 47: { '5s': 1, '4d': 10 }, 57: { '4f': 0, '5d': 1 }, 58: { '4f': 1, '5d': 1 }, 64: { '4f': 7, '5d': 1 }, 78: { '6s': 1, '5d': 9 }, 79: { '6s': 1, '5d': 10 },
    89: { '5f': 0, '6d': 1 }, 90: { '5f': 0, '6d': 2 }, 91: { '5f': 2, '6d': 1 }, 92: { '5f': 3, '6d': 1 }, 93: { '5f': 4, '6d': 1 }, 96: { '5f': 7, '6d': 1 }, 103: { '6d': 0, '7p': 1 } };

  function place(z) {
    const starts = [[1, 1], [3, 2], [11, 3], [19, 4], [37, 5], [55, 6], [87, 7]];
    let period = 1, first = 1;
    for (const [s, p] of starts) if (z >= s) { first = s; period = p; }
    const i = z - first + 1;
    let group = null;
    if (period === 1) group = z === 1 ? 1 : 18;
    else if (period <= 3) group = i <= 2 ? i : i + 10;
    else if (period <= 5) group = i;
    else group = i <= 2 ? i : i <= 16 ? null : i === 17 ? 3 : i - 14;
    const block = group === null ? 'f' : z === 2 || group <= 2 ? 's' : group <= 12 ? 'd' : 'p';
    return { period, group, block };
  }

  /** Subshell -> electrons for element z. */
  function filling(z) {
    const c = {};
    let left = z;
    for (const s of ORDER) { const k = Math.min(CAP[s[1]], left); if (k) c[s] = k; left -= k; if (!left) break; }
    Object.assign(c, EXCEPT[z] || {});
    for (const k of Object.keys(c)) if (!c[k]) delete c[k];
    return c;
  }
  const byNL = (a, b) => (+a[0] - +b[0]) || ('spdf'.indexOf(a[1]) - 'spdf'.indexOf(b[1]));
  function configuration(z) {
    const c = filling(z);
    const core = NOBLE.find(([n]) => n < z);
    let coreFill = {};
    if (core) coreFill = filling(core[0]);
    const rest = Object.keys(c).filter(s => !coreFill[s]).sort(byNL).map(s => `${s}${c[s]}`); // a noble-gas core is full, so its subshells never change
    return (core ? `[${core[1]}] ` : '') + rest.join(' ');
  }
  function shells(z) {
    const c = filling(z), out = [];
    for (const s of Object.keys(c)) out[+s[0] - 1] = (out[+s[0] - 1] || 0) + c[s];
    return Array.from(out, x => x || 0);
  }

  const ELEMENTS = DATA.map((row, i) => {
    const [sym, name, mass, fam] = row.split(' ');
    const z = i + 1;
    const synthetic = mass[0] === '[';
    const p = place(z);
    return { z, sym, name, mass: Number(mass.replace(/[[\]]/g, '')), massText: mass, synthetic, fam, family: FAMILY[fam],
      state: z >= 100 ? 'Unknown' : GAS.has(z) ? 'Gas' : LIQUID.has(z) ? 'Liquid' : 'Solid', radioactive: z === 43 || z === 61 || z >= 84, ...p };
  });
  const BY_SYM = new Map(ELEMENTS.map(e => [e.sym, e]));

  function valence(e) {
    if (e.z === 2) return '2';
    if (e.group === 1 || e.group === 2) return String(e.group);
    if (e.group >= 13) return String(e.group - 10);
    return 'varies (d- or f-block)';
  }

  /** Molar mass of a formula like Ca(OH)2 or CuSO4·5H2O -> { total, parts: Map symbol -> count }. */
  function formulaMass(text) {
    const src = String(text || '').trim().replace(/\s+/g, '');
    if (!src) L.fail('Enter a formula, like H2O or CuSO4·5H2O.');
    if (src.length > 100) L.fail('Keep the formula under 100 characters.');
    const parts = new Map();
    const add = (m, k) => { for (const [s, n] of m) parts.set(s, (parts.get(s) || 0) + n * k); };
    for (const piece of src.split(/[·.*•]/)) {
      if (!piece) L.fail('The formula has a dot with nothing on one side. Write it like CuSO4·5H2O.');
      const lead = /^(\d+)(.*)$/.exec(piece);
      const k = lead ? +lead[1] : 1;
      const body = lead ? lead[2] : piece;
      if (!body) L.fail(`"${piece}" is a number with no formula after it.`);
      let pos = 0;
      const group = close => {
        const m = new Map();
        while (pos < body.length) {
          const ch = body[pos];
          if (ch === '(' || ch === '[') {
            pos++;
            const inner = group(ch === '(' ? ')' : ']');
            const n = count();
            for (const [s, c] of inner) m.set(s, (m.get(s) || 0) + c * n);
          } else if (ch === ')' || ch === ']') {
            if (ch !== close) L.fail(`The brackets in "${src}" do not match.`);
            pos++;
            return m;
          } else {
            const sym = /^[A-Z][a-z]?/.exec(body.slice(pos));
            if (!sym) L.fail(`"${ch}" in "${src}" is not the start of an element symbol. Symbols start with a capital letter, like Na or Cl.`);
            let s = sym[0];
            if (!BY_SYM.has(s) && s.length === 2 && BY_SYM.has(s[0])) s = s[0];
            if (!BY_SYM.has(s)) L.fail(`"${sym[0]}" is not an element symbol.`);
            pos += s.length;
            const n = count();
            m.set(s, (m.get(s) || 0) + n);
          }
        }
        if (close) L.fail(`A bracket in "${src}" is not closed.`);
        return m;
      };
      const count = () => {
        const d = /^\d+/.exec(body.slice(pos));
        if (!d) return 1;
        pos += d[0].length;
        const n = +d[0];
        if (n < 1 || n > 10000) L.fail('Each count in the formula must be from 1 to 10,000.');
        return n;
      };
      add(group(null), k);
    }
    let total = 0;
    for (const [s, n] of parts) total += BY_SYM.get(s).mass * n;
    return { total, parts };
  }

  const FILTERS = { all: 'All elements', gas: 'Gases at room temperature', liquid: 'Liquids at room temperature', radioactive: 'Radioactive (no stable isotope)' };
  for (const k of Object.keys(FAMILY)) FILTERS[k] = FAMILY[k] + 's';

  function matches(q) {
    const s = q.trim().toLowerCase();
    if (!s) return ELEMENTS.slice();
    if (/^\d+$/.test(s)) return ELEMENTS.filter(e => e.z === +s);
    const alias = ALIASES[s];
    const rank = e => e.sym.toLowerCase() === s || alias === e.sym ? 0 : e.name.toLowerCase() === s ? 1 : e.name.toLowerCase().startsWith(s) ? 2 : e.name.toLowerCase().includes(s) ? 3 : s.length > 3 && e.family.toLowerCase().includes(s.replace(/s$/, '')) ? 4 : 9;
    return ELEMENTS.map(e => [rank(e), e]).filter(x => x[0] < 9).sort((a, b) => a[0] - b[0] || a[1].z - b[1].z).map(x => x[1]);
  }

  const massShow = e => e.synthetic ? `[${e.mass}] (mass number of the longest-lived isotope)` : `${e.massText} u`;
  const groupShow = e => e.group === null ? 'none (f-block)' : String(e.group);

  const spec = {
    inputs: [
      { id: 'q', label: 'Search: name, symbol, atomic number or family', type: 'text', value: 'Fe', placeholder: 'Iron, Fe, 26 or halogen' },
      { id: 'filter', label: 'Show', type: 'select', value: 'all', options: Object.keys(FILTERS).map(k => ({ value: k, label: FILTERS[k] })) },
      { id: 'formula', label: 'Molar mass of a formula (optional)', type: 'text', value: '', placeholder: 'H2O, Ca(OH)2, CuSO4·5H2O' }
    ],
    compute(v) {
      const q = String(v.q || '');
      if (q.length > 40) L.fail('Keep the search under 40 characters.');
      const f = String(v.filter || 'all');
      L.choice(FILTERS, f, 'filter');
      const keep = e => f === 'all' || (f === 'gas' ? e.state === 'Gas' : f === 'liquid' ? e.state === 'Liquid' : f === 'radioactive' ? e.radioactive : e.fam === f);
      const formula = String(v.formula || '').trim();
      if (formula) {
        const { total, parts } = formulaMass(formula);
        const synth = [...parts.keys()].filter(s => BY_SYM.get(s).synthetic);
        return {
          items: [
            { label: `Molar mass of ${formula}`, value: `${L.fmt(total, 3)} g/mol` },
            { label: 'Atoms in one formula unit', value: String(L.sum([...parts.values()])) },
            { label: 'Elements', value: [...parts.keys()].map(s => `${BY_SYM.get(s).name} (${s})`).join(', ') }
          ],
          table: { caption: 'Mass by element', columns: ['Element', 'Atoms', 'Atomic mass', 'Mass (g/mol)', 'Mass %'],
            rows: [...parts].map(([s, n]) => { const e = BY_SYM.get(s); return [`${e.name} (${s})`, n, e.massText, L.fmt(e.mass * n, 3), L.pct(e.mass * n / total * 100, 2)]; }) },
          note: 'Uses IUPAC standard atomic weights to 4 or 5 significant figures, so the last decimal can differ slightly from your textbook.' + (synth.length ? ` ${synth.join(', ')} has no standard atomic weight; the mass number of its longest-lived isotope is used.` : '')
        };
      }
      const list = matches(q).filter(keep);
      if (!list.length) L.fail(q.trim() ? `No element matches "${q.trim()}"${f !== 'all' ? ' in this filter' : ''}. Try a name (Iron), a symbol (Fe) or a number from 1 to 118.` : 'No elements in this filter.');
      const e = list[0];
      const sh = shells(e.z);
      const items = [
        { label: `${e.z} · ${e.sym}`, value: e.name, highlight: true },
        { label: 'Atomic mass', value: massShow(e) },
        { label: 'Group, period, block', value: `group ${groupShow(e)}, period ${e.period}, ${e.block}-block` },
        { label: 'Family', value: e.family },
        { label: 'State at room temperature', value: e.state },
        { label: 'Electron configuration', value: configuration(e.z) + (e.z >= 104 ? ' (predicted)' : '') },
        { label: 'Electrons per shell', value: sh.join(', ') + (e.z >= 104 ? ' (predicted)' : '') },
        { label: 'Valence electrons', value: valence(e) }
      ];
      if (e.radioactive) items.push({ label: 'Radioactive', value: 'yes, no stable isotope' });
      return {
        items,
        table: { caption: list.length === 1 ? '1 element' : `${list.length} elements (the first is shown above)`, columns: ['Z', 'Symbol', 'Name', 'Atomic mass', 'Group', 'Period', 'Family', 'State'],
          rows: list.map(x => [x.z, x.sym, x.name, x.massText, x.group === null ? 'f' : x.group, x.period, x.family, x.state]) },
        note: 'Masses: IUPAC standard atomic weights (abridged); a value in [brackets] is the mass number of the longest-lived isotope. Lutetium and lawrencium are placed in group 3, as IUPAC recommends; lanthanum to ytterbium and actinium to nobelium form the f-block. Families follow the usual school chart; some books class polonium and astatine as metalloids.'
      };
    }
  };
  return { meta, spec, ELEMENTS, configuration, shells, place, formulaMass, matches };
});
