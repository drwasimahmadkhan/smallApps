(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'pythagoras-calculator', name: 'Pythagoras Calculator', tagline: 'Missing side of a right triangle',
    features: ['Find the hypotenuse or a missing leg', 'Step-by-step working for homework', 'Both acute angles, area, perimeter and height to the hypotenuse', 'Checks whether three sides make a right triangle'] };

  /** Missing side from two known ones. Blank = null. c is the hypotenuse. */
  function solve(a, b, c) {
    const blanks = [a, b, c].filter(x => x === null).length;
    if (blanks !== 1) return { a, b, c, check: blanks === 0 };
    if (c === null) return { a, b, c: Math.hypot(a, b), find: 'c' };
    const leg = a === null ? b : a;
    if (leg >= c) L.fail('The hypotenuse c is the longest side, so it must be longer than the other side you typed.');
    const other = Math.sqrt((c - leg) * (c + leg)); // (c − a)(c + a) avoids cancellation
    return a === null ? { a: other, b, c, find: 'a' } : { a, b: other, c, find: 'b' };
  }

  /**
   * True when all three sides are whole numbers, checked exactly with BigInt on the two typed
   * sides (a float check would call 1,000,000,000 and 1 a triple, since the hypotenuse rounds to a whole number).
   */
  function isTriple(r) {
    const known = r.find === 'c' ? [r.a, r.b] : [r.c, r.find === 'a' ? r.b : r.a];
    if (!known.every(x => Number.isSafeInteger(x))) return false;
    const [p, q] = known.map(BigInt);
    const sq = r.find === 'c' ? p * p + q * q : p * p - q * q;
    const root = BigInt(Math.round(Math.sqrt(Number(sq))));
    for (const t of [root - 1n, root, root + 1n]) if (t > 0n && t * t === sq) return true;
    return false;
  }

  function steps(r, show) {
    const sq = x => show(x * x);
    if (r.find === 'c') return [`c² = a² + b²`, `c² = ${show(r.a)}² + ${show(r.b)}² = ${sq(r.a)} + ${sq(r.b)} = ${show(r.a * r.a + r.b * r.b)}`, `c = √${show(r.a * r.a + r.b * r.b)} = ${show(r.c)}`];
    const known = r.find === 'a' ? 'b' : 'a';
    const k = r[known];
    return [`${r.find}² = c² − ${known}²`, `${r.find}² = ${show(r.c)}² − ${show(k)}² = ${sq(r.c)} − ${sq(k)} = ${show(r.c * r.c - k * k)}`, `${r.find} = √${show(r.c * r.c - k * k)} = ${show(r[r.find])}`];
  }

  function read(v, id, label) {
    const raw = v[id] === undefined || v[id] === null ? '' : String(v[id]).trim();
    return raw === '' ? null : L.num(raw, label, { positive: true, max: 1e12 });
  }

  const spec = {
    inputs: [
      { id: 'a', label: 'Side a (leg)', type: 'number', value: '3' },
      { id: 'b', label: 'Side b (leg)', type: 'number', value: '4' },
      { id: 'c', label: 'Side c (hypotenuse, opposite the right angle)', type: 'number', value: '' },
      { id: 'dp', label: 'Decimal places', type: 'number', value: '4' }
    ],
    compute(v) {
      const a = read(v, 'a', 'Side a'), b = read(v, 'b', 'Side b'), c = read(v, 'c', 'Side c');
      const dpRaw = v.dp === undefined || v.dp === null || String(v.dp).trim() === '' ? '4' : v.dp;
      const dp = L.num(dpRaw, 'Decimal places', { integer: true, min: 0, max: 10 });
      const r = solve(a, b, c);
      if (!r.find && !r.check) L.fail('Fill in exactly two sides and leave the one you want blank (or fill all three to check a triangle).');
      const show = x => L.fmtSmart(x, dp);
      if (r.check) {
        const lhs = a * a + b * b, rhs = c * c, ok = Math.abs(lhs - rhs) <= 1e-9 * rhs;
        return { items: [{ label: 'Right triangle?', value: ok ? 'Yes: a² + b² = c²' : 'No: a² + b² ≠ c²' }, { label: 'a² + b²', value: show(lhs) }, { label: 'c²', value: show(rhs) },
          { label: 'Kind of triangle', value: a + b <= c || a + c <= b || b + c <= a ? 'Not a triangle at all' : ok ? 'Right-angled' : lhs > rhs ? 'Acute at the angle opposite c' : 'Obtuse at the angle opposite c' }],
        note: 'Side c is taken as the side opposite the angle being tested.' };
      }
      const A = Math.atan2(r.a, r.b) * 180 / Math.PI;
      const ints = isTriple(r);
      return {
        items: [
          { label: 'Side ' + r.find + (r.find === 'c' ? ' (hypotenuse)' : ''), value: show(r[r.find]) },
          { label: 'Angle A (opposite a)', value: L.fmt(A, 2) + '°' },
          { label: 'Angle B (opposite b)', value: L.fmt(90 - A, 2) + '°' },
          { label: 'Area', value: show(r.a * r.b / 2) },
          { label: 'Perimeter', value: show(r.a + r.b + r.c) },
          { label: 'Height to the hypotenuse', value: show(r.a * r.b / r.c) },
          { label: 'Pythagorean triple (all whole numbers)?', value: ints ? 'Yes' : 'No' }
        ],
        text: 'Working:\n' + steps(r, show).join('\n')
      };
    }
  };
  return { meta, spec, solve, isTriple };
});
