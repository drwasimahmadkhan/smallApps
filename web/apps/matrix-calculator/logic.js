(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'matrix-calculator', name: 'Matrix Calculator', tagline: 'Add, multiply and find determinant and inverse',
    features: ['A + B, A − B and A × B for matrices up to 8 × 8', 'Determinant, inverse and transpose of A', 'Exact fraction arithmetic: the inverse of [[1,2],[3,4]] shows 3/2, not 1.4999999', 'Entries can be whole numbers, decimals or fractions like 1/3; show results as fractions or decimals'] };

  // ---- exact fractions (BigInt), always in lowest terms with a positive denominator ----
  const abs = x => (x < 0n ? -x : x);
  function gcd(a, b) { a = abs(a); b = abs(b); while (b) [a, b] = [b, a % b]; return a; }
  function F(n, d) { if (d === undefined) d = 1n; if (d < 0n) { n = -n; d = -d; } const g = gcd(n, d) || 1n; return { n: n / g, d: d / g }; }
  const add = (a, b) => F(a.n * b.d + b.n * a.d, a.d * b.d);
  const sub = (a, b) => F(a.n * b.d - b.n * a.d, a.d * b.d);
  const mul = (a, b) => F(a.n * b.n, a.d * b.d);
  const div = (a, b) => F(a.n * b.d, a.d * b.n);
  const ZERO = F(0n), ONE = F(1n);
  const isZero = a => a.n === 0n;

  function parseEntry(t, where) {
    let m;
    if ((m = /^([+-]?)(\d{1,12})\/(\d{1,12})$/.exec(t))) {
      if (/^0+$/.test(m[3])) L.fail(`${where}: "${t}" divides by 0.`);
      return F(BigInt(m[1] + m[2]), BigInt(m[3]));
    }
    if ((m = /^([+-]?)(\d{0,12})(?:\.(\d{0,10}))?$/.exec(t)) && /\d/.test(t)) {
      const fp = m[3] || '';
      return F(BigInt(m[1] + ((m[2] || '0') + fp)), 10n ** BigInt(fp.length));
    }
    return L.fail(`${where}: "${t.slice(0, 20)}" is not a number. Use whole numbers, decimals or fractions like 1/3.`);
  }
  /** Rows on separate lines (or separated by ;), entries by spaces or commas. */
  function parseMatrix(text, name) {
    const lines = String(text === undefined || text === null ? '' : text).split(/[\n;]/).map(l => l.trim()).filter(Boolean);
    if (!lines.length) L.fail(`Enter matrix ${name}: one row per line, numbers separated by spaces.`);
    if (lines.length > 8) L.fail(`Matrix ${name} has ${lines.length} rows; at most 8 are allowed.`);
    const rows = lines.map((l, i) => l.replace(/^\[|\]$/g, '').split(/[\s,]+/).filter(Boolean).map((t, j) => parseEntry(t, `Matrix ${name}, row ${i + 1}, column ${j + 1}`)));
    const cols = rows[0].length;
    if (cols > 8) L.fail(`Matrix ${name} has ${cols} columns; at most 8 are allowed.`);
    rows.forEach((r, i) => { if (r.length !== cols) L.fail(`Matrix ${name}: row ${i + 1} has ${r.length} numbers but row 1 has ${cols}. Every row needs the same count.`); });
    return rows;
  }
  const size = M => `${M.length} × ${M[0].length}`;
  function square(M, name) { if (M.length !== M[0].length) L.fail(`Matrix ${name} is ${size(M)}; this needs a square matrix (same number of rows and columns).`); }

  function addM(A, B, minus) {
    if (A.length !== B.length || A[0].length !== B[0].length) L.fail(`A is ${size(A)} and B is ${size(B)}; to ${minus ? 'subtract' : 'add'} them they must be the same size.`);
    return A.map((r, i) => r.map((x, j) => (minus ? sub : add)(x, B[i][j])));
  }
  function mulM(A, B) {
    if (A[0].length !== B.length) L.fail(`A is ${size(A)} and B is ${size(B)}; A × B needs A's column count (${A[0].length}) to equal B's row count (${B.length}).`);
    return A.map(r => B[0].map((_, j) => r.reduce((s, x, k) => add(s, mul(x, B[k][j])), ZERO)));
  }
  const transpose = A => A[0].map((_, j) => A.map(r => r[j]));
  /** Gaussian elimination with row swaps; exact. */
  function det(A) {
    const M = A.map(r => r.slice()), n = M.length;
    let d = ONE;
    for (let c = 0; c < n; c++) {
      let p = c;
      while (p < n && isZero(M[p][c])) p++;
      if (p === n) return ZERO;
      if (p !== c) { [M[p], M[c]] = [M[c], M[p]]; d = F(-d.n, d.d); }
      d = mul(d, M[c][c]);
      for (let r = c + 1; r < n; r++) {
        if (isZero(M[r][c])) continue;
        const k = div(M[r][c], M[c][c]);
        for (let j = c; j < n; j++) M[r][j] = sub(M[r][j], mul(k, M[c][j]));
      }
    }
    return d;
  }
  /** Gauss-Jordan on [A | I]. */
  function inverse(A) {
    const n = A.length;
    const M = A.map((r, i) => r.concat(A.map((_, j) => (i === j ? ONE : ZERO))));
    for (let c = 0; c < n; c++) {
      let p = c;
      while (p < n && isZero(M[p][c])) p++;
      if (p === n) L.fail('The determinant of A is 0, so A has no inverse (it is singular).');
      [M[p], M[c]] = [M[c], M[p]];
      const piv = M[c][c];
      M[c] = M[c].map(x => div(x, piv));
      for (let r = 0; r < n; r++) {
        if (r === c || isZero(M[r][c])) continue;
        const k = M[r][c];
        M[r] = M[r].map((x, j) => sub(x, mul(k, M[c][j])));
      }
    }
    return M.map(r => r.slice(n));
  }

  /** Decimal rounded half away from zero to `dp` places, without floating point. */
  function toDecimal(f, dp) {
    const scale = 10n ** BigInt(dp);
    const neg = f.n < 0n;
    const q = (abs(f.n) * scale * 2n + f.d) / (2n * f.d);
    if (q === 0n) return '0';
    let s = q.toString().padStart(dp + 1, '0');
    s = s.slice(0, s.length - dp) + (dp ? '.' + s.slice(s.length - dp) : '');
    s = s.replace(/\.?0+$/, '');
    return (neg ? '-' : '') + s;
  }
  const showFrac = f => (f.d === 1n ? String(f.n) : `${f.n}/${f.d}`);

  const OPS = { add: 'A + B', sub: 'A − B', mul: 'A × B', det: 'Determinant of A', inv: 'Inverse of A', tr: 'Transpose of A' };
  const spec = {
    inputs: [
      { id: 'a', label: 'Matrix A (one row per line)', type: 'textarea', rows: 4, value: '1 2\n3 4' },
      { id: 'b', label: 'Matrix B (for A + B, A − B and A × B)', type: 'textarea', rows: 4, value: '5 6\n7 8' },
      { id: 'op', label: 'Calculate', type: 'select', value: 'inv', options: Object.keys(OPS).map(k => ({ value: k, label: OPS[k] })) },
      { id: 'show', label: 'Show results as', type: 'select', value: 'frac', options: [{ value: 'frac', label: 'Exact fractions' }, { value: 'dec', label: 'Decimals (6 places)' }] }
    ],
    compute(v) {
      const op = String(v.op || 'add');
      if (!Object.hasOwn(OPS, op)) L.fail('Choose what to calculate.');
      const asDec = String(v.show || 'frac') === 'dec';
      const fmt = f => (asDec ? toDecimal(f, 6) : showFrac(f));
      const A = parseMatrix(v.a, 'A');
      let R = null, d = null;
      if (op === 'add' || op === 'sub' || op === 'mul') {
        const B = parseMatrix(v.b, 'B');
        R = op === 'mul' ? mulM(A, B) : addM(A, B, op === 'sub');
      } else if (op === 'tr') R = transpose(A);
      else {
        square(A, 'A');
        d = det(A);
        if (op === 'inv') R = inverse(A);
      }
      const items = [{ label: OPS[op], value: R ? `${size(R)} matrix below` : fmt(d) }];
      if (d) {
        items.push({ label: 'Determinant of A', value: fmt(d) + (asDec && d.d !== 1n ? ` (exactly ${showFrac(d)})` : '') });
        items.push({ label: 'Invertible?', value: isZero(d) ? 'No: the determinant is 0' : 'Yes' });
      }
      items.push({ label: 'Size of A', value: size(A) });
      const M = R || A;
      const cells = M.map(r => r.map(fmt));
      const w = Math.max.apply(null, cells.map(r => Math.max.apply(null, r.map(c => c.length))));
      return {
        items,
        table: { caption: R ? 'Result' : 'Matrix A', columns: [''].concat(M[0].map((_, j) => `Col ${j + 1}`)), rows: cells.map((r, i) => [`Row ${i + 1}`].concat(r)) },
        text: cells.map(r => r.map(c => c.padStart(w)).join('  ')).join('\n'),
        note: 'Arithmetic is exact: every entry is kept as a fraction, so decimals are only rounded for display.'
      };
    }
  };
  return { meta, spec, parseMatrix, det, inverse, mulM, addM, transpose, toDecimal, showFrac };
});
