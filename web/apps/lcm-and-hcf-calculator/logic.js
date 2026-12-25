(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'lcm-and-hcf-calculator', name: 'LCM and HCF Calculator', tagline: 'Least common multiple and highest common factor',
    features: ['Any count of whole numbers', 'Prime factorisation of each number', 'Exact results with big integers'] };
  const gcd = (a, b) => { while (b) [a, b] = [b, a % b]; return a < 0n ? -a : a; };
  // ---- exact factorisation for whole numbers (BigInt): trial division, then Pollard's rho ----
  function modpowB(b, e, m) { let r = 1n; b %= m; while (e > 0n) { if (e & 1n) r = r * b % m; b = b * b % m; e >>= 1n; } return r; }
  /** Deterministic Miller-Rabin for n < 3.3e24 (first 12 prime bases). */
  function isPrimeBig(n) {
    if (n < 2n) return false;
    for (const p of [2n, 3n, 5n, 7n, 11n, 13n, 17n, 19n, 23n, 29n, 31n, 37n]) { if (n === p) return true; if (n % p === 0n) return false; }
    let d = n - 1n, s = 0; while (!(d & 1n)) { d >>= 1n; s++; }
    for (const a of [2n, 3n, 5n, 7n, 11n, 13n, 17n, 19n, 23n, 29n, 31n, 37n]) {
      let x = modpowB(a, d, n); if (x === 1n || x === n - 1n) continue;
      let comp = true; for (let i = 1; i < s; i++) { x = x * x % n; if (x === n - 1n) { comp = false; break; } }
      if (comp) return false;
    }
    return true;
  }
  function gcdB(a, b) { while (b) [a, b] = [b, a % b]; return a < 0n ? -a : a; }
  /**
   * Pollard's rho within a shared step budget, so a hard 30-digit number cannot freeze the page. A BigInt GCD costs far
   * more than a step, so the differences of up to 128 steps are multiplied together and share one GCD.
   */
  function rho(n, budget) {
    if (n % 2n === 0n) return 2n;
    const diff = (a, b) => (a > b ? a - b : b - a);
    for (let c = 1n; c < 50n; c++) {
      let x = 2n, y = 2n, d = 1n;
      const f = v => (v * v + c) % n;
      while (d === 1n) {
        if (budget.left <= 0) return null;
        const x0 = x, y0 = y;
        let product = 1n, steps = 0;
        while (steps < 128 && budget.left > 0) {
          budget.left--; steps++;
          x = f(x); y = f(f(y)); product = product * diff(x, y) % n;
        }
        d = gcdB(product, n);
        budget.gcds = (budget.gcds || 0) + 1;
        if (d === n) { // several factors fell in the same batch: walk it again one step at a time
          x = x0; y = y0; d = 1n;
          while (d === 1n) { x = f(x); y = f(f(y)); d = gcdB(diff(x, y), n); }
        }
      }
      if (d !== n) return d;
    }
    return null;
  }
  /** Prime factors as a sorted map {prime: exponent}; `complete` is false if a part could not be split. */
  function factorize(n, budget) {
    budget = budget || { left: 300000 };
    const out = new Map(); let complete = true;
    const add = p => out.set(p, (out.get(p) || 0) + 1);
    let x = n;
    for (let p = 2n; p < 1000n && p * p <= x; p += p === 2n ? 1n : 2n) while (x % p === 0n) { add(p); x /= p; }
    const stack = x > 1n ? [x] : [];
    while (stack.length) {
      const m = stack.pop();
      if (isPrimeBig(m)) { add(m); continue; }
      const d = rho(m, budget);
      if (!d) { add(m); complete = false; continue; }
      stack.push(d, m / d);
    }
    return { factors: new Map([...out].sort((a, b) => (a[0] < b[0] ? -1 : 1))), complete };
  }
  function factorText(n, budget) {
    const r = factorize(n, budget);
    const s = [...r.factors].map(([p, k]) => (k > 1 ? p + '^' + k : String(p))).join(' × ') || '1';
    return r.complete ? s : s + ' (last part too large to split quickly)';
  }
  function factor(n, budget) { return factorText(n, budget); }
  /** Euclid's algorithm for the HCF, one division per row: a = q × b + r. */
  function euclid(nums) {
    const rows = [];
    let h = nums[0];
    for (const n of nums.slice(1)) {
      let a = h > n ? h : n, b = h > n ? n : h;
      if (nums.length > 2) rows.push([`HCF(${h}, ${n})`, '']);
      while (b) { const q = a / b, r = a % b; rows.push([String(rows.length + 1), `${a} = ${q} × ${b} + ${r}`]); [a, b] = [b, r]; }
      h = a;
      if (nums.length > 2) rows.push(['', `HCF so far: ${h}`]);
    }
    return rows;
  }
  function parse(text) {
    const parts = String(text).split(/[\s,;]+/).filter(Boolean);
    if (parts.length < 2) L.fail('Enter at least two whole numbers.');
    return parts.map(p => { if (!/^\d{1,30}$/.test(p) || /^0+$/.test(p)) L.fail(`"${p}" is not a positive whole number.`); return BigInt(p); });
  }
  function calc(nums) {
    let h = nums[0], l = nums[0];
    for (const n of nums.slice(1)) { h = gcd(h, n); l = l / gcd(l, n) * n; }
    return { hcf: h, lcm: l };
  }
  const spec = {
    inputs: [{ id: 'nums', label: 'Numbers (separated by commas or spaces)', type: 'text', value: '12, 18, 30' },
      { id: 'show', label: 'Show working', type: 'select', value: 'factors', options: [{ value: 'factors', label: 'Prime factors of each number' }, { value: 'euclid', label: "Euclid's division steps for the HCF" }] }],
    compute(v) {
      const nums = parse(v.nums);
      if (nums.length > 100) L.fail('Enter at most 100 numbers.');
      const show = v.show || 'factors';
      L.choice({ factors: 1, euclid: 1 }, show, 'way to show the working');
      const r = calc(nums);
      const budget = { left: 300000 }; // about a second of factoring for the whole page
      const items = [{ label: 'HCF (GCD)', value: String(r.hcf) }, { label: 'LCM', value: String(r.lcm) }, { label: 'HCF prime factors', value: factor(r.hcf, budget) }];
      if (r.lcm < 10n ** 30n) items.push({ label: 'LCM prime factors', value: factor(r.lcm, budget) });
      items.push({ label: 'Co-prime (HCF is 1)?', value: r.hcf === 1n ? 'Yes' : 'No' });
      const table = show === 'euclid'
        ? { caption: "Euclid's algorithm: divide, then divide the divisor by the remainder until the remainder is 0", columns: ['Step', 'Division'], rows: euclid(nums), limit: 500 }
        : { caption: 'Prime factors', columns: ['Number', 'Prime factors', 'LCM ÷ number'], rows: nums.map(n => [String(n), factor(n, budget), String(r.lcm / n)]) };
      return { items, table };
    }
  };
  return { meta, spec, calc, parse, factor, rho, euclid };
});
