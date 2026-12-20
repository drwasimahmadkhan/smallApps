(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'scientific-calculator',
    name: 'Scientific Calculator',
    tagline: 'Trig, logs and powers in the browser',
    features: ['Type whole expressions like 2sin(30) + 3^2 or sqrt(2)/2, one per line', 'Degrees or radians; sin(180°) is exactly 0 and tan(90°) is refused instead of a huge wrong number',
      'Logs (ln, log, log2, log with any base), powers, roots, factorial, nCr and nPr, hyperbolic functions, percent', 'Save values in names (r = 3, then pi r^2) and use ans for the line above',
      'Follows the usual order of operations: -2^2 = -4, 2^3^2 = 512, 6/2(1+2) = 9']
  };

  const MAX_LINES = 200, MAX_LEN = 500, MAX_DEPTH = 60;
  const CONSTANTS = { pi: Math.PI, e: Math.E, tau: 2 * Math.PI, phi: (1 + Math.sqrt(5)) / 2 };

  function tokenize(src) {
    const s = String(src).replace(/[×·]/g, '*').replace(/÷/g, '/').replace(/[−–]/g, '-').replace(/π/g, ' pi ').replace(/\*\*/g, '^').replace(/°/g, ' deg ');
    const out = [];
    let i = 0;
    while (i < s.length) {
      const c = s[i];
      if (/\s/.test(c)) { i++; continue; }
      const num = /^(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?/.exec(s.slice(i));
      if (num) {
        if (/^[\d.]/.test(s.slice(i + num[0].length)) || (/^\.\d*\./.test(s.slice(i)))) L.fail(`"${s.slice(i, i + num[0].length + 1)}" is not a number.`);
        out.push({ t: 'num', v: Number(num[0]), at: i }); i += num[0].length; continue;
      }
      const id = /^[A-Za-z_][A-Za-z0-9_]*/.exec(s.slice(i));
      if (id) { out.push({ t: 'id', v: id[0].toLowerCase(), at: i }); i += id[0].length; continue; }
      if ('+-*/^(),!%√'.includes(c)) { out.push({ t: c, at: i }); i++; continue; }
      L.fail(`The character "${c}" is not understood. Use + - * / ^ ( ) and names like sin, log, sqrt.`);
    }
    return out;
  }

  function factorial(n) {
    if (!Number.isInteger(n) || n < 0) L.fail(`Factorial needs a whole number 0 or more (got ${fmtNum(n, 10)}).`);
    if (n > 170) L.fail('Factorial is only possible up to 170! (171! is too large for a calculator).');
    let r = 1;
    for (let k = 2; k <= n; k++) r *= k;
    return r;
  }

  function combos(n, r, perm) {
    const name = perm ? 'nPr' : 'nCr';
    if (!Number.isInteger(n) || !Number.isInteger(r) || n < 0 || r < 0) L.fail(`${name} needs whole numbers 0 or more.`);
    if (r > n) L.fail(`${name}: r (${r}) cannot be more than n (${n}).`);
    if (n > 1e6) L.fail(`${name}: n must be at most 1,000,000.`);
    let out = 1;
    if (perm) { for (let k = 0; k < r; k++) { out *= n - k; if (!Number.isFinite(out)) break; } }
    else { const k2 = Math.min(r, n - r); for (let k = 1; k <= k2; k++) { out = out * (n - k2 + k) / k; if (!Number.isFinite(out)) break; } }
    if (!Number.isFinite(out)) L.fail(`${name}(${n}, ${r}) is too large for a calculator.`);
    return out < 2 ** 53 ? Math.round(out) : out;
  }

  /** Trig with angles in degrees or radians; exact 0 / ±1 at multiples of 90 degrees. */
  function trig(fn, x, deg) {
    if (deg) {
      const r = ((x % 360) + 360) % 360;
      if (Number.isInteger(r / 90) || Math.abs(r - Math.round(r / 90) * 90) < 1e-12) {
        const q = Math.round(r / 90) % 4; // 0, 90, 180, 270
        const sin = [0, 1, 0, -1][q], cos = [1, 0, -1, 0][q];
        if (fn === 'sin') return sin;
        if (fn === 'cos') return cos;
        if (cos === 0) L.fail(`tan(${fmtNum(x, 10)}°) is undefined (cos is 0 there).`);
        return sin / cos;
      }
      x = x * Math.PI / 180;
    }
    if (fn === 'tan' && Math.abs(Math.cos(x)) < 1e-12) L.fail('tan is undefined there (cos is 0, an odd multiple of π/2).');
    const r = Math[fn](x);
    // sin(π) comes out as 1.2 × 10⁻¹⁶ in floating point; a value that small from an angle that is not tiny is rounding noise.
    return Math.abs(r) < 1e-15 && Math.abs(x) >= 1e-3 ? 0 : r;
  }

  function inverse(fn, x, deg) {
    if ((fn === 'asin' || fn === 'acos') && (x < -1 || x > 1)) L.fail(`${fn}(${fmtNum(x, 10)}) needs a value from -1 to 1.`);
    const r = Math[fn](x);
    return deg ? r * 180 / Math.PI : r;
  }

  function needPositive(name, x) { if (!(x > 0)) L.fail(`${name}(${fmtNum(x, 10)}) needs a number greater than 0.`); return x; }

  const FUNCS = {
    sin: [1, (a, d) => trig('sin', a[0], d)], cos: [1, (a, d) => trig('cos', a[0], d)], tan: [1, (a, d) => trig('tan', a[0], d)],
    asin: [1, (a, d) => inverse('asin', a[0], d)], acos: [1, (a, d) => inverse('acos', a[0], d)], atan: [1, (a, d) => inverse('atan', a[0], d)],
    sinh: [1, a => Math.sinh(a[0])], cosh: [1, a => Math.cosh(a[0])], tanh: [1, a => Math.tanh(a[0])],
    sqrt: [1, a => { if (a[0] < 0) L.fail(`sqrt(${fmtNum(a[0], 10)}) is not a real number.`); return Math.sqrt(a[0]); }],
    cbrt: [1, a => Math.cbrt(a[0])],
    root: [2, a => {
      const [x, n] = a;
      if (!Number.isInteger(n) || n === 0) L.fail('root(x, n) needs a whole number n other than 0.');
      if (x < 0 && n % 2 === 0) L.fail(`An even root of a negative number (${fmtNum(x, 10)}) is not a real number.`);
      return x < 0 ? -Math.pow(-x, 1 / n) : Math.pow(x, 1 / n);
    }],
    ln: [1, a => Math.log(needPositive('ln', a[0]))],
    log: [[1, 2], a => {
      const x = needPositive('log', a[0]);
      if (a.length === 1) return Math.log10(x);
      const b = a[1];
      if (!(b > 0) || b === 1) L.fail('The base of a log must be greater than 0 and not 1.');
      return Math.log(x) / Math.log(b);
    }],
    log2: [1, a => Math.log2(needPositive('log2', a[0]))],
    exp: [1, a => Math.exp(a[0])],
    abs: [1, a => Math.abs(a[0])], floor: [1, a => Math.floor(a[0])], ceil: [1, a => Math.ceil(a[0])],
    round: [[1, 2], a => {
      if (a.length === 1) return Math.round(a[0]);
      if (!Number.isInteger(a[1]) || a[1] < 0 || a[1] > 12) L.fail('round(x, places) needs 0 to 12 places.');
      return L.round(a[0], a[1]);
    }],
    fact: [1, a => factorial(a[0])],
    ncr: [2, a => combos(a[0], a[1], false)], npr: [2, a => combos(a[0], a[1], true)],
    mod: [2, a => { if (a[1] === 0) L.fail('mod(a, 0) is undefined: cannot divide by zero.'); return a[0] - a[1] * Math.floor(a[0] / a[1]); }],
    min: [[1, 20], a => Math.min.apply(null, a)], max: [[1, 20], a => Math.max.apply(null, a)]
  };
  const RESERVED = new Set(Object.keys(FUNCS).concat(Object.keys(CONSTANTS), ['ans', 'deg']));

  /** Evaluate one expression. vars: Map of saved names. deg: angles in degrees. */
  function evaluate(src, opts) {
    const o = opts || {};
    const deg = !!o.deg, vars = o.vars || new Map();
    const text = String(src);
    if (text.length > MAX_LEN) L.fail(`An expression can be at most ${MAX_LEN} characters.`);
    const toks = tokenize(text);
    if (!toks.length) L.fail('Type an expression, like 2 + 3 * 4.');
    let p = 0, depth = 0;
    const peek = () => toks[p], next = () => toks[p++];
    const expect = t => { const k = next(); if (!k || k.t !== t) L.fail(t === ')' ? 'A bracket is not closed: add ")".' : `Expected "${t}".`); };
    const deeper = () => { if (++depth > MAX_DEPTH) L.fail('The expression is nested too deeply.'); };

    function expr() {
      deeper();
      let v = term();
      while (peek() && (peek().t === '+' || peek().t === '-')) { const op = next().t; const r = term(); v = op === '+' ? v + r : v - r; }
      depth--;
      return v;
    }
    const startsFactor = k => k && (k.t === 'num' || k.t === 'id' || k.t === '(' || k.t === '√');
    function term() {
      let v = unary();
      for (;;) {
        const k = peek();
        if (k && (k.t === '*' || k.t === '/')) {
          next();
          const r = unary();
          if (k.t === '/' && r === 0) L.fail('Cannot divide by zero.');
          v = k.t === '*' ? v * r : v / r;
        } else if (startsFactor(k)) v = v * unary(); // implicit: 2pi, 3(4+1), 2 sin(30)
        else return v;
      }
    }
    function unary() {
      const k = peek();
      if (k && (k.t === '-' || k.t === '+')) { next(); deeper(); const v = unary(); depth--; return k.t === '-' ? -v : v; }
      return power();
    }
    function power() {
      const base = postfix();
      if (peek() && peek().t === '^') {
        next();
        deeper();
        const ex = unary(); // right-associative: 2^3^2 = 2^9, and 2^-1 works
        depth--;
        if (base === 0 && ex < 0) L.fail('0 to a negative power is undefined (division by zero).');
        const r = Math.pow(base, ex);
        if (Number.isNaN(r)) L.fail(`(${fmtNum(base, 10)})^(${fmtNum(ex, 10)}) is not a real number; for odd roots of negatives use cbrt(x) or root(x, n).`);
        return r;
      }
      return base;
    }
    function postfix() {
      let v = primary();
      while (peek() && (peek().t === '!' || peek().t === '%' || (peek().t === 'id' && peek().v === 'deg'))) {
        const k = next();
        if (k.t === '!') v = factorial(v);
        else if (k.t === '%') v = v / 100;
        else v = deg ? v : v * Math.PI / 180; // 30° typed in radian mode is turned into radians
      }
      return v;
    }
    function primary() {
      const k = next();
      if (!k) L.fail('The expression ends too early: something is missing after the last operator.');
      if (k.t === 'num') return k.v;
      if (k.t === '(') { const v = expr(); expect(')'); return v; }
      if (k.t === '√') { deeper(); const v = postfix(); depth--; return FUNCS.sqrt[1]([v]); }
      if (k.t === 'id') {
        if (L.hasOwn(FUNCS, k.v)) {
          if (!peek() || peek().t !== '(') L.fail(`Put brackets after ${k.v}, like ${k.v}(30).`);
          next();
          const args = [];
          if (peek() && peek().t === ')') L.fail(`${k.v}() needs a value inside the brackets.`);
          args.push(expr());
          while (peek() && peek().t === ',') { next(); args.push(expr()); }
          expect(')');
          const [n, fn] = FUNCS[k.v];
          const [lo, hi] = Array.isArray(n) ? n : [n, n];
          if (args.length < lo || args.length > hi) L.fail(`${k.v} takes ${lo === hi ? lo : lo + ' to ' + hi} value${hi === 1 ? '' : 's'} (got ${args.length}).`);
          return fn(args, deg);
        }
        if (L.hasOwn(CONSTANTS, k.v)) return CONSTANTS[k.v];
        if (vars.has(k.v)) return vars.get(k.v);
        if (k.v === 'ans') L.fail('ans is the result of the line above; the first line has none.');
        L.fail(`"${k.v}" is not a known function or saved name.`);
      }
      if (k.t === ')') L.fail('A ")" has no matching "(".');
      L.fail(`"${k.t}" is in the wrong place.`);
    }

    const v = expr();
    if (p < toks.length && toks[p].t === ',') L.fail('A comma can only separate values inside a function, like log(8, 2). Write 1000, not 1,000.');
    if (p < toks.length) L.fail(toks[p].t === ')' ? 'A ")" has no matching "(".' : `"${toks[p].t === 'num' ? toks[p].v : toks[p].t === 'id' ? toks[p].v : toks[p].t}" is in the wrong place.`);
    if (!Number.isFinite(v)) L.fail('The result is too large for a calculator (beyond about 1.8 × 10³⁰⁸).');
    return v === 0 ? 0 : v; // no -0
  }

  const SUP = { '-': '⁻', '+': '', 0: '⁰', 1: '¹', 2: '²', 3: '³', 4: '⁴', 5: '⁵', 6: '⁶', 7: '⁷', 8: '⁸', 9: '⁹' };
  /** Show x to `sig` significant figures; very large or tiny values in × 10ⁿ form. */
  function fmtNum(x, sig) {
    if (!Number.isFinite(x)) return '—';
    if (x === 0) return '0';
    const a = Math.abs(x);
    if (a >= 1e15 || a < 1e-6) return fmtSci(x, sig);
    const r = Number(x.toPrecision(sig));
    return r.toLocaleString('en-US', { maximumFractionDigits: 15 });
  }
  function fmtSci(x, sig) {
    const [m, e] = x.toExponential(sig - 1).split('e');
    const mant = String(Number(m));
    return `${mant} × 10${String(Number(e)).replace(/./g, c => SUP[c])}`;
  }

  /** Run every line: "name = expr" saves a value, ans is the previous result. */
  function runLines(text, deg) {
    const raw = L.lines(text).map(s => s.trim());
    const lines = raw.map((s, i) => ({ s, n: i + 1 })).filter(x => x.s !== '' && !x.s.startsWith('#'));
    if (!lines.length) L.fail('Type an expression, like 2 + 3 * 4 or sin(30).');
    if (lines.length > MAX_LINES) L.fail(`At most ${MAX_LINES} lines at a time.`);
    const vars = new Map();
    const out = [];
    for (const { s, n } of lines) {
      const m = /^([A-Za-z_][A-Za-z0-9_]*)\s*=(?!=)\s*(.*)$/.exec(s);
      const name = m ? m[1].toLowerCase() : null;
      if (name && RESERVED.has(name)) L.fail(`Line ${n}: "${name}" is a built-in name; choose another name to save into.`);
      try {
        const v = evaluate(m ? m[2] : s, { deg, vars });
        if (name) vars.set(name, v);
        vars.set('ans', v);
        out.push({ line: n, expr: s, name, value: v });
      } catch (e) {
        if (e && e.name === 'InputError') L.fail(`Line ${n} (${s.length > 40 ? s.slice(0, 40) + '…' : s}): ${e.message}`);
        throw e;
      }
    }
    return out;
  }

  const spec = {
    inputs: [
      { id: 'expr', label: 'Expressions (one per line)', type: 'textarea', rows: 6, wide: true,
        value: 'sin(30) + cos(60)\n2^10\nlog(1000) + ln(e^2)\nr = 2.5\npi r^2\nsqrt(2)/2\n5! / (nCr(5, 2) * 2)',
        help: 'Functions: sin cos tan asin acos atan sinh cosh tanh sqrt cbrt root(x,n) ln log log(x,base) log2 exp abs round floor ceil fact nCr nPr mod min max. Constants: pi e. Use ^ for powers, ! for factorial, % for percent, ans for the line above.' },
      { id: 'angle', label: 'Angles in', type: 'select', value: 'deg', options: [{ value: 'deg', label: 'Degrees' }, { value: 'rad', label: 'Radians' }] },
      { id: 'sig', label: 'Significant figures', type: 'number', value: '10' }
    ],
    compute(v) {
      const unit = v.angle === undefined || v.angle === '' ? 'deg' : v.angle;
      L.choice({ deg: 1, rad: 1 }, unit, 'angle unit');
      const sig = L.num(v.sig, 'Significant figures', { integer: true, min: 1, max: 15 });
      const rows = runLines(v.expr, unit === 'deg');
      const last = rows[rows.length - 1];
      const shown = r => (r.name ? `${r.name} = ` : '') + fmtNum(r.value, sig);
      return {
        items: [{ label: last.expr, value: '= ' + fmtNum(last.value, sig) }]
          .concat(rows.slice(0, -1).reverse().slice(0, 7).map(r => ({ label: r.expr, value: '= ' + fmtNum(r.value, sig) }))),
        table: { caption: 'Every line', columns: ['Line', 'Expression', 'Result'], rows: rows.map(r => [r.line, r.expr, shown(r)]) },
        note: `Angles are in ${unit === 'deg' ? 'degrees' : 'radians'}. Results are rounded to ${sig} significant figure${sig === 1 ? '' : 's'}; like any calculator, the last digits of very long decimals can be off by rounding.`
      };
    }
  };
  return { meta, spec, evaluate, runLines, fmtNum, trig };
});
