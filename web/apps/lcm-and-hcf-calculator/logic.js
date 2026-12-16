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
  function rho(n) {
    if (n % 2n === 0n) return 2n;
    for (let c = 1n; c < 50n; c++) {
      let x = 2n, y = 2n, d = 1n;
      const f = v => (v * v + c) % n;
      while (d === 1n) { x = f(x); y = f(f(y)); d = gcdB(x > y ? x - y : y - x, n); }
      if (d !== n) return d;
    }
    return null;
  }
  /** Prime factors as a sorted map {prime: exponent}; `complete` is false if a part could not be split. */
  function factorize(n) {
    const out = new Map(); let complete = true;
    const add = p => out.set(p, (out.get(p) || 0) + 1);
    let x = n;
    for (let p = 2n; p < 1000n && p * p <= x; p += p === 2n ? 1n : 2n) while (x % p === 0n) { add(p); x /= p; }
    const stack = x > 1n ? [x] : [];
    while (stack.length) {
      const m = stack.pop();
      if (isPrimeBig(m)) { add(m); continue; }
      const d = rho(m);
      if (!d) { add(m); complete = false; continue; }
      stack.push(d, m / d);
    }
    return { factors: new Map([...out].sort((a, b) => (a[0] < b[0] ? -1 : 1))), complete };
  }
  function factorText(n) {
    const r = factorize(n);
    const s = [...r.factors].map(([p, k]) => (k > 1 ? p + '^' + k : String(p))).join(' × ') || '1';
    return r.complete ? s : s + ' (last part not split)';
  }
  function factor(n) { return factorText(n); }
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
    inputs: [{ id: 'nums', label: 'Numbers (separated by commas or spaces)', type: 'text', value: '12, 18, 30' }],
    compute(v) {
      const nums = parse(v.nums);
      if (nums.length > 100) L.fail('Enter at most 100 numbers.');
      const r = calc(nums);
      const items = [{ label: 'HCF (GCD)', value: String(r.hcf) }, { label: 'LCM', value: String(r.lcm) }, { label: 'HCF prime factors', value: factor(r.hcf) }];
      if (r.lcm < 10n ** 30n) items.push({ label: 'LCM prime factors', value: factor(r.lcm) });
      items.push({ label: 'Co-prime (HCF is 1)?', value: r.hcf === 1n ? 'Yes' : 'No' });
      return { items,
        table: { caption: 'Prime factors', columns: ['Number', 'Prime factors', 'LCM ÷ number'], rows: nums.map(n => [String(n), factor(n), String(r.lcm / n)]) } };
    }
  };
  return { meta, spec, calc, parse, factor };
});
