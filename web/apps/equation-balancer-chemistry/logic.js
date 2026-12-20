(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'equation-balancer-chemistry',
    name: 'Equation Balancer (Chemistry)',
    tagline: 'Balance simple chemical equations',
    features: ['Type an equation like Fe + O2 -> Fe2O3 and get the smallest whole-number coefficients', 'Brackets and hydrates: Ca(OH)2, Al2(SO4)3, CuSO4·5H2O', 'Ionic equations with charges written as Fe^3+ or e^-',
      'Atom count for each element on both sides', 'Check your own coefficients: shows which elements do not balance', 'Explains when an equation cannot be balanced or mixes two separate reactions']
  };

  const ELEMENTS = new Set(('H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co Ni Cu Zn Ga Ge As Se Br Kr Rb Sr Y Zr Nb Mo Tc Ru Rh Pd Ag Cd In Sn Sb Te I Xe ' +
    'Cs Ba La Ce Pr Nd Pm Sm Eu Gd Tb Dy Ho Er Tm Yb Lu Hf Ta W Re Os Ir Pt Au Hg Tl Pb Bi Po At Rn Fr Ra Ac Th Pa U Np Pu Am Cm Bk Cf Es Fm Md No Lr Rf Db Sg Bh Hs Mt Ds Rg Cn Nh Fl Mc Lv Ts Og').split(' '));
  const MAX_SPECIES = 12, MAX_MULT = 999;

  /** Atoms in one formula (no charge): {Fe: 2, O: 3}. Handles (), [], and hydrates after · or *. */
  function parseFormula(f) {
    const src = String(f);
    const parts = src.split(/[·•*.]/);
    const total = {};
    for (let pi = 0; pi < parts.length; pi++) {
      let part = parts[pi].trim();
      if (!part) L.fail(`"${src}" has an empty part around the hydrate dot.`);
      let mult = 1;
      const lead = /^(\d+)(.*)$/.exec(part);
      if (lead && pi > 0) { mult = Number(lead[1]); part = lead[2]; }
      const atoms = group(part, src);
      for (const el of Object.keys(atoms)) total[el] = (total[el] || 0) + atoms[el] * mult;
    }
    return total;
  }

  function group(s, whole) {
    let i = 0;
    const readCount = () => {
      const m = /^\d+/.exec(s.slice(i));
      if (!m) return 1;
      i += m[0].length;
      const n = Number(m[0]);
      if (n < 1 || n > MAX_MULT) L.fail(`The number ${m[0]} in ${whole} must be from 1 to ${MAX_MULT}.`);
      return n;
    };
    function seq(close) {
      const out = {};
      while (i < s.length) {
        const c = s[i];
        if (c === '(' || c === '[') {
          i++;
          const inner = seq(c === '(' ? ')' : ']');
          const n = readCount();
          for (const el of Object.keys(inner)) out[el] = (out[el] || 0) + inner[el] * n;
          continue;
        }
        if (c === ')' || c === ']') {
          if (c !== close) L.fail(`The brackets in ${whole} do not match.`);
          i++;
          return out;
        }
        const m = /^[A-Z][a-z]?/.exec(s.slice(i));
        if (!m) L.fail(`"${c}" in ${whole} is not understood. Elements start with a capital letter, like Na or Cl.`);
        let sym = m[0];
        if (!ELEMENTS.has(sym) && sym.length === 2 && ELEMENTS.has(sym[0])) sym = sym[0]; // "Co" is cobalt but "CO" reads as C then O already
        if (!ELEMENTS.has(sym)) L.fail(`"${m[0]}" in ${whole} is not an element symbol.`);
        i += sym.length;
        const n = readCount();
        out[sym] = (out[sym] || 0) + n;
      }
      if (close) L.fail(`A bracket in ${whole} is not closed.`);
      return out;
    }
    const r = seq(null);
    if (!Object.keys(r).length) L.fail(`"${whole}" has no elements.`);
    return r;
  }

  /** One species: leading coefficient (ignored), formula, optional charge ^2+ / ^- / e^-. */
  function parseSpecies(raw) {
    let s = raw.replace(/\s+/g, '');
    const lead = /^(\d+)(?=[A-Z(\[e])/.exec(s);
    const given = lead ? Number(lead[1]) : null;
    if (lead) s = s.slice(lead[0].length);
    let charge = 0;
    const ch = /\^(\d*)([+-])$/.exec(s) || /\{(\d*)([+-])\}$/.exec(s);
    if (ch) {
      charge = (ch[1] ? Number(ch[1]) : 1) * (ch[2] === '+' ? 1 : -1);
      s = s.slice(0, s.length - ch[0].length);
      if (Math.abs(charge) > 9) L.fail(`The charge on ${raw.trim()} must be at most 9.`);
    }
    if (s === 'e' && charge === -1) return { text: 'e', atoms: {}, charge: -1, given };
    if (!s) L.fail(`"${raw.trim()}" has no formula.`);
    return { text: s, atoms: parseFormula(s), charge, given };
  }

  function splitSide(side, name) {
    // A "+" right after "^" or "^2" is a charge; protect it before splitting on "+".
    const protectedSide = side.replace(/\^(\d*)\+/g, '^$1\u0001').replace(/\{(\d*)\+\}/g, '{$1\u0001}');
    const parts = protectedSide.split('+').map(p => p.replace(/\u0001/g, '+').trim());
    if (parts.some(p => !p)) L.fail(`The ${name} side has a "+" with nothing next to it.`);
    return parts.map(parseSpecies);
  }

  function parseEquation(eq) {
    const s = String(eq === undefined || eq === null ? '' : eq).trim();
    if (!s) L.fail('Type an equation, like H2 + O2 -> H2O.');
    if (s.length > 300) L.fail('The equation is too long (at most 300 characters).');
    const sides = s.split(/\s*(?:<=>|<->|->|=>|→|⟶|⇌|=)\s*/);
    if (sides.length !== 2) L.fail('Use one arrow between the two sides, like A + B -> C (-> or = or →).');
    const left = splitSide(sides[0], 'left'), right = splitSide(sides[1], 'right');
    if (!left.length || !right.length) L.fail('Both sides need at least one substance.');
    if (left.length + right.length > MAX_SPECIES) L.fail(`At most ${MAX_SPECIES} substances in one equation.`);
    return { left, right };
  }

  // ---- exact fractions with BigInt ----
  const babs = x => (x < 0n ? -x : x);
  function gcd(a, b) { a = babs(a); b = babs(b); while (b) [a, b] = [b, a % b]; return a; }
  function frac(n, d) { if (d === undefined) d = 1n; if (d < 0n) { n = -n; d = -d; } const g = gcd(n, d) || 1n; return [n / g, d / g]; }
  const sub = (a, b) => frac(a[0] * b[1] - b[0] * a[1], a[1] * b[1]);
  const mul = (a, b) => frac(a[0] * b[0], a[1] * b[1]);
  const div = (a, b) => frac(a[0] * b[1], a[1] * b[0]);

  /** Null space of an integer matrix (rows x cols), as rational vectors. */
  function nullSpace(m, cols) {
    const A = m.map(r => r.map(x => frac(BigInt(x))));
    const pivots = [];
    let row = 0;
    for (let c = 0; c < cols && row < A.length; c++) {
      let p = row;
      while (p < A.length && A[p][c][0] === 0n) p++;
      if (p === A.length) continue;
      [A[row], A[p]] = [A[p], A[row]];
      const pv = A[row][c];
      A[row] = A[row].map(x => div(x, pv));
      for (let r = 0; r < A.length; r++) {
        if (r !== row && A[r][c][0] !== 0n) { const f = A[r][c]; A[r] = A[r].map((x, j) => sub(x, mul(f, A[row][j]))); }
      }
      pivots.push(c);
      row++;
    }
    const free = [];
    for (let c = 0; c < cols; c++) if (!pivots.includes(c)) free.push(c);
    return free.map(fc => {
      const v = Array.from({ length: cols }, () => frac(0n));
      v[fc] = frac(1n);
      pivots.forEach((pc, r) => { v[pc] = frac(-A[r][fc][0], A[r][fc][1]); });
      return v;
    });
  }

  function lcm(a, b) { return a / gcd(a, b) * b; }

  /** Balance: returns whole-number coefficients (left then right), smallest possible. */
  function balance(eq) {
    const species = eq.left.concat(eq.right);
    const elements = [...new Set(species.flatMap(s => Object.keys(s.atoms)))];
    const leftEls = new Set(eq.left.flatMap(s => Object.keys(s.atoms))), rightEls = new Set(eq.right.flatMap(s => Object.keys(s.atoms)));
    for (const el of elements) {
      if (!leftEls.has(el)) L.fail(`${el} appears only on the right side, so the equation cannot balance. Check the formulas.`);
      if (!rightEls.has(el)) L.fail(`${el} appears only on the left side, so the equation cannot balance. Check the formulas.`);
    }
    const sign = i => (i < eq.left.length ? 1 : -1);
    const rows = elements.map(el => species.map((s, i) => sign(i) * (s.atoms[el] || 0)));
    if (species.some(s => s.charge)) rows.push(species.map((s, i) => sign(i) * s.charge));
    const ns = nullSpace(rows, species.length);
    if (ns.length === 0) L.fail('This equation cannot be balanced: no whole numbers make every element (and charge) equal. Check the formulas.');
    if (ns.length > 1) L.fail('This equation can be balanced in more than one way: it mixes two or more separate reactions. Balance each reaction on its own.');
    const vec = ns[0];
    const den = vec.reduce((acc, x) => lcm(acc, x[1]), 1n);
    let ints = vec.map(x => x[0] * (den / x[1]));
    const g = ints.reduce((acc, x) => gcd(acc, x), 0n);
    ints = ints.map(x => x / g);
    if (ints.every(x => x <= 0n)) ints = ints.map(x => -x);
    if (ints.some(x => x <= 0n)) L.fail('This equation cannot be balanced with these substances on these sides: one of them would need a zero or negative amount. Check which side each substance belongs on.');
    if (ints.some(x => x > 1000000n)) L.fail('The coefficients would be over a million: check the formulas.');
    return ints.map(Number);
  }

  const SUB = { 0: '₀', 1: '₁', 2: '₂', 3: '₃', 4: '₄', 5: '₅', 6: '₆', 7: '₇', 8: '₈', 9: '₉' };
  const SUPC = { 0: '⁰', 1: '¹', 2: '²', 3: '³', 4: '⁴', 5: '⁵', 6: '⁶', 7: '⁷', 8: '⁸', 9: '⁹', '+': '⁺', '-': '⁻' };
  function show(s, pretty) {
    let t = s.text;
    if (pretty) t = t.replace(/([A-Za-z)\]])(\d+)/g, (m, a, d) => a + d.replace(/\d/g, c => SUB[c])).replace(/[*.]/g, '·');
    if (s.charge) {
      const c = (Math.abs(s.charge) === 1 ? '' : String(Math.abs(s.charge))) + (s.charge > 0 ? '+' : '-');
      t += pretty ? c.replace(/./g, ch => SUPC[ch]) : '^' + c;
    }
    return t;
  }
  function write(eq, coefs, pretty) {
    const term = (s, c) => (c === 1 ? '' : c + ' ') + show(s, pretty);
    const n = eq.left.length;
    return eq.left.map((s, i) => term(s, coefs[i])).join(' + ') + (pretty ? ' → ' : ' -> ') + eq.right.map((s, i) => term(s, coefs[n + i])).join(' + ');
  }

  /** Atoms of each element (and charge) on each side for given coefficients. */
  function tally(eq, coefs) {
    const elements = [...new Set(eq.left.concat(eq.right).flatMap(s => Object.keys(s.atoms)))];
    const n = eq.left.length;
    const side = (list, off, el) => list.reduce((a, s, i) => a + coefs[off + i] * (el === null ? s.charge : (s.atoms[el] || 0)), 0);
    const rows = elements.map(el => ({ el, left: side(eq.left, 0, el), right: side(eq.right, n, el) }));
    if (eq.left.concat(eq.right).some(s => s.charge)) rows.push({ el: 'Charge', left: side(eq.left, 0, null), right: side(eq.right, n, null) });
    return rows;
  }

  function readCoefs(text, count) {
    const parts = String(text).split(/[\s,;]+/).filter(Boolean);
    if (parts.length !== count) L.fail(`Give ${count} coefficients to check (one for each substance, left to right); you gave ${parts.length}.`);
    return parts.map((p, i) => L.num(p, `coefficient ${i + 1}`, { integer: true, min: 1, max: 1000000 }));
  }

  const spec = {
    inputs: [
      { id: 'equation', label: 'Equation', type: 'text', value: 'Fe + O2 -> Fe2O3', wide: true,
        help: 'Use -> or = between the sides and + between substances. Brackets and hydrates work: Al2(SO4)3, CuSO4·5H2O. Charges: Fe^3+, OH^-, e^-.' },
      { id: 'check', label: 'Check my coefficients (optional)', type: 'text', value: '', placeholder: 'e.g. 4 3 2',
        help: 'One whole number per substance, left to right.' },
      { id: 'style', label: 'Show formulas as', type: 'select', value: 'pretty', options: [{ value: 'pretty', label: 'Subscripts (Fe₂O₃)' }, { value: 'plain', label: 'Plain text (Fe2O3)' }] }
    ],
    compute(v) {
      const style = v.style === undefined || v.style === '' ? 'pretty' : v.style;
      L.choice({ pretty: 1, plain: 1 }, style, 'display style');
      const pretty = style === 'pretty';
      const eq = parseEquation(v.equation);
      const coefs = balance(eq);
      const rows = tally(eq, coefs);
      const items = [
        { label: 'Balanced equation', value: write(eq, coefs, pretty) },
        { label: 'Coefficients (left to right)', value: coefs.join(', ') },
        { label: 'Atoms on each side', value: rows.filter(r => r.el !== 'Charge').map(r => `${r.el} ${r.left}`).join(', ') }
      ];
      let note = '';
      const typed = eq.left.concat(eq.right).map(s => s.given);
      if (typed.some(x => x !== null)) note = 'Numbers typed in front of formulas were ignored when balancing; put them in "Check my coefficients" to test them. ';
      if (String(v.check || '').trim()) {
        const mine = readCoefs(v.check, coefs.length);
        const t = tally(eq, mine);
        const off = t.filter(r => r.left !== r.right);
        let verdict;
        if (off.length) verdict = 'Not balanced: ' + off.map(r => `${r.el} ${r.left} on the left, ${r.right} on the right`).join('; ');
        else {
          const k = mine[0] / coefs[0];
          verdict = mine.every((c, i) => c === coefs[i]) ? 'Balanced, and in the smallest whole numbers' : `Balanced, but every coefficient can be divided by ${L.fmtSmart(k)}`;
        }
        items.push({ label: 'Your coefficients', value: verdict, highlight: !off.length });
      }
      return {
        items,
        table: { caption: 'Atom count in the balanced equation', columns: ['Element', 'Left side', 'Right side'], rows: rows.map(r => [r.el, r.left, r.right]) },
        note: note + 'Balancing only matches atoms and charge; it does not tell you whether the reaction really happens.'
      };
    }
  };
  return { meta, spec, parseFormula, parseEquation, balance, write };
});
