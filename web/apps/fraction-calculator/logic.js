(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'fraction-calculator', name: 'Fraction Calculator', tagline: 'Add, subtract, multiply and divide fractions',
    features: ['Type fractions (3/4), mixed numbers (1 1/2), whole numbers or decimals (0.75)', 'Exact answers with whole-number arithmetic, no rounding errors', 'Simplest form, mixed number, decimal (repeating digits in brackets) and percent', 'Step-by-step working with the lowest common denominator'] };

  const abs = x => (x < 0n ? -x : x);
  function gcd(a, b) { a = abs(a); b = abs(b); while (b) [a, b] = [b, a % b]; return a; }
  /** A fraction in lowest terms with a positive denominator. */
  function frac(n, d) {
    if (d === 0n) L.fail('A fraction cannot have 0 as its denominator.');
    if (d < 0n) { n = -n; d = -d; }
    const g = gcd(n, d) || 1n;
    return { n: n / g, d: d / g };
  }

  const MAXD = 12; // digits per part, so inputs stay readable
  function parse(text, label) {
    const s = String(text === undefined || text === null ? '' : text).trim().replace(/\s+/g, ' ');
    if (s === '') L.fail(`Enter ${label}, for example 3/4 or 1 1/2.`);
    let m;
    const big = (x, what) => { if (x.length > MAXD) L.fail(`${label}: the ${what} is too long (at most ${MAXD} digits).`); return BigInt(x); };
    if ((m = /^([+-]?) ?(\d+) (\d+) ?\/ ?(\d+)$/.exec(s))) { // mixed number
      const w = big(m[2], 'whole part'), n = big(m[3], 'numerator'), d = big(m[4], 'denominator');
      if (d === 0n) L.fail(`${label}: the denominator cannot be 0.`);
      const f = frac(w * d + n, d);
      return m[1] === '-' ? { n: -f.n, d: f.d } : f;
    }
    if ((m = /^([+-]?) ?(\d+) ?\/ ?(\d+)$/.exec(s))) {
      const n = big(m[2], 'numerator'), d = big(m[3], 'denominator');
      if (d === 0n) L.fail(`${label}: the denominator cannot be 0.`);
      return frac(m[1] === '-' ? -n : n, d);
    }
    if ((m = /^([+-]?)(\d*)(?:\.(\d*))?$/.exec(s)) && /\d/.test(s)) {
      const ip = m[2] || '0', fp = m[3] || '';
      const n = big(ip + fp, 'number'), d = 10n ** BigInt(fp.length);
      return frac(m[1] === '-' ? -n : n, d);
    }
    return L.fail(`${label}: "${s}" is not a fraction. Use forms like 3/4, -2/5, 1 1/2, 7 or 0.25.`);
  }

  const lcm = (a, b) => a / gcd(a, b) * b;
  const show = f => (f.d === 1n ? String(f.n) : `${f.n}/${f.d}`);
  function mixed(f) {
    if (f.d === 1n || abs(f.n) < f.d) return show(f);
    const sign = f.n < 0n ? '-' : '', n = abs(f.n);
    return `${sign}${n / f.d} ${n % f.d}/${f.d}`;
  }
  /** Exact decimal; a repeating part goes in brackets: 1/6 = 0.1(6). */
  function decimal(f, maxDigits) {
    const lim = maxDigits || 60;
    const sign = f.n < 0n ? '-' : '';
    let n = abs(f.n);
    const whole = n / f.d;
    let r = n % f.d;
    if (r === 0n) return sign + whole;
    const digits = [], seen = new Map();
    while (r !== 0n && !seen.has(r) && digits.length < lim) {
      seen.set(r, digits.length);
      r *= 10n;
      digits.push(String(r / f.d));
      r %= f.d;
    }
    if (r === 0n) return `${sign}${whole}.${digits.join('')}`;
    if (seen.has(r)) { const i = seen.get(r); return `${sign}${whole}.${digits.slice(0, i).join('')}(${digits.slice(i).join('')})`; }
    return `${sign}${whole}.${digits.join('')}...`;
  }

  function calc(a, op, b) {
    if (op === 'add' || op === 'sub') {
      const den = lcm(a.d, b.d);
      const x = a.n * (den / a.d), y = b.n * (den / b.d);
      const raw = op === 'add' ? x + y : x - y;
      const sym = op === 'add' ? '+' : '−';
      return { result: frac(raw, den), steps: [
        `Lowest common denominator of ${a.d} and ${b.d} is ${den}.`,
        `${show(a)} = ${x}/${den} and ${show(b)} = ${y}/${den}.`,
        `${x}/${den} ${sym} ${y}/${den} = ${raw}/${den}.`] };
    }
    if (op === 'mul' || op === 'div') {
      let c = b;
      const steps = [];
      if (op === 'div') {
        if (b.n === 0n) L.fail('You cannot divide by zero.');
        c = frac(b.d, b.n);
        steps.push(`Dividing by ${show(b)} is the same as multiplying by its reciprocal ${show(c)}.`);
      }
      const n = a.n * c.n, d = a.d * c.d;
      steps.push(`Multiply tops and bottoms: (${a.n} × ${c.n}) / (${a.d} × ${c.d}) = ${n}/${d}.`);
      return { result: frac(n, d), steps };
    }
    return L.fail('Choose an operation.');
  }

  const SYM = { add: '+', sub: '−', mul: '×', div: '÷' };
  const spec = {
    inputs: [
      { id: 'a', label: 'First fraction', type: 'text', value: '2 1/3', placeholder: '3/4 or 1 1/2' },
      { id: 'op', label: 'Operation', type: 'select', value: 'sub', options: [{ value: 'add', label: '+ add' }, { value: 'sub', label: '− subtract' }, { value: 'mul', label: '× multiply' }, { value: 'div', label: '÷ divide' }] },
      { id: 'b', label: 'Second fraction', type: 'text', value: '3 1/2', placeholder: '2/5' }
    ],
    compute(v) {
      const op = String(v.op || 'add');
      if (!Object.hasOwn(SYM, op)) L.fail('Choose an operation.');
      const a = parse(v.a, 'First fraction'), b = parse(v.b, 'Second fraction');
      const r = calc(a, op, b);
      const f = r.result;
      const raw = r.steps[r.steps.length - 1].match(/= (-?\d+\/\d+)\.$/);
      if (raw && raw[1] !== show(f)) r.steps.push(`Simplify: ${raw[1]} = ${show(f)}${f.d === 1n ? '' : ` (divide top and bottom by ${gcd(BigInt(raw[1].split('/')[0]), BigInt(raw[1].split('/')[1]))})`}.`);
      const pct = frac(f.n * 100n, f.d);
      return {
        items: [
          { label: `${show(a)} ${SYM[op]} ${show(b)}`, value: show(f) },
          { label: 'Mixed number', value: mixed(f) },
          { label: 'Decimal', value: decimal(f) },
          { label: 'Percent', value: decimal(pct, 8) + '%' }
        ],
        text: r.steps.join('\n'),
        note: 'Digits in brackets repeat for ever: 0.1(6) means 0.1666...'
      };
    }
  };
  return { meta, spec, parse, calc, decimal, mixed, show };
});
