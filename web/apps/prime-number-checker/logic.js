(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'prime-number-checker', name: 'Prime Number Checker', tagline: 'Test primes and list primes in a range',
    features: ['Exact test for numbers up to 2⁵³ (deterministic Miller–Rabin)', 'Full prime factorisation when not prime', 'List all primes in a range (up to 1 million wide)', 'Nearest primes below and above'] };
  function modpow(b, e, m) { let r = 1n; b %= m; while (e > 0n) { if (e & 1n) r = r * b % m; b = b * b % m; e >>= 1n; } return r; }
  function isPrime(n) {
    if (n < 2) return false;
    for (const p of [2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37]) { if (n === p) return true; if (n % p === 0) return false; }
    const N = BigInt(n); let d = N - 1n, s = 0; while (!(d & 1n)) { d >>= 1n; s++; }
    for (const a of [2n, 3n, 5n, 7n, 11n, 13n, 17n, 19n, 23n, 29n, 31n, 37n]) {
      let x = modpow(a, d, N); if (x === 1n || x === N - 1n) continue;
      let comp = true; for (let i = 1; i < s; i++) { x = x * x % N; if (x === N - 1n) { comp = false; break; } }
      if (comp) return false;
    }
    return true;
  }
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
  function smallestFactor(n) { if (n % 2 === 0) return 2; for (let i = 3; i * i <= n; i += 2) { if (n % i === 0) return i; if (i > 3e6) return null; } return n; }
  function primesIn(a, b) {
    if (b - a > 1e6) L.fail('The range can be at most 1,000,000 numbers wide.');
    if (b > 1e12) L.fail('Listing primes works for numbers up to 1,000,000,000,000; test a single bigger number above.');
    const lo = Math.max(2, a), size = b - lo + 1; if (size <= 0) return [];
    const mark = new Uint8Array(size), lim = Math.floor(Math.sqrt(b));
    const base = new Uint8Array(lim + 1);
    for (let i = 2; i <= lim; i++) if (!base[i]) { for (let j = i * i; j <= lim; j += i) base[j] = 1; let s = Math.max(i * i, Math.ceil(lo / i) * i); for (let j = s; j <= b; j += i) mark[j - lo] = 1; }
    const out = []; for (let i = 0; i < size; i++) if (!mark[i]) out.push(lo + i); return out;
  }
  const spec = {
    inputs: [
      { id: 'n', label: 'Number to test', type: 'number', value: '97' },
      { id: 'from', label: 'List primes from', type: 'number', value: '1' },
      { id: 'to', label: 'to', type: 'number', value: '100' }
    ],
    compute(v) {
      const n = L.num(v.n, 'Number', { integer: true, min: 0, max: Number.MAX_SAFE_INTEGER });
      const a = L.num(v.from || '0', 'From', { integer: true, min: 0, max: Number.MAX_SAFE_INTEGER }), b = L.num(v.to || '0', 'To', { integer: true, min: 0, max: Number.MAX_SAFE_INTEGER });
      if (b < a) L.fail('"to" must be at least "from".');
      const p = isPrime(n), list = primesIn(a, b);
      const items = [{ label: L.fmt(n, 0), value: p ? 'is prime' : n < 2 ? 'is not prime (primes are whole numbers above 1)' : 'is not prime' }];
      if (!p && n > 1) {
        const fz = factorize(BigInt(n));
        const f = Number([...fz.factors.keys()][0]);
        items.push({ label: 'Smallest factor', value: L.fmt(f, 0) + ' (' + L.fmt(f, 0) + ' × ' + L.fmt(n / f, 0) + ')' }, { label: 'Prime factors', value: factorText(BigInt(n)) });
      }
      if (n >= 3) { let q = n - 1; while (q >= 2 && !isPrime(q)) q--; if (q >= 2) items.push({ label: 'Previous prime', value: L.fmt(q, 0) }); }
      if (n < Number.MAX_SAFE_INTEGER - 1000) { let q = n + 1; while (!isPrime(q)) q++; items.push({ label: 'Next prime', value: L.fmt(q, 0) }); }
      items.push({ label: `Primes from ${L.fmt(a, 0)} to ${L.fmt(b, 0)}`, value: L.fmt(list.length, 0) });
      // The whole list (at most 78,498 primes in a 1,000,000-wide range) so the download is complete.
      return { items, text: list.length ? list.join(', ') : `No primes from ${L.fmt(a, 0)} to ${L.fmt(b, 0)}.`, filename: 'primes.txt' };
    }
  };
  return { meta, spec, isPrime, primesIn, smallestFactor, factorize, factorText };
});
