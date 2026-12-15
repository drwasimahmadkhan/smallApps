(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'lcm-and-hcf-calculator', name: 'LCM and HCF Calculator', tagline: 'Least common multiple and highest common factor',
    features: ['Any count of whole numbers', 'Prime factorisation of each number', 'Exact results with big integers'] };
  const gcd = (a, b) => { while (b) [a, b] = [b, a % b]; return a < 0n ? -a : a; };
  function factor(n) {
    const out = []; let x = n;
    for (let p = 2n; p * p <= x; p += p === 2n ? 1n : 2n) { let k = 0; while (x % p === 0n) { x /= p; k++; } if (k) out.push(k > 1 ? p + '^' + k : String(p)); if (p > 100000n) break; }
    if (x > 1n) out.push(String(x));
    return out.join(' × ') || '1';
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
    inputs: [{ id: 'nums', label: 'Numbers (separated by commas or spaces)', type: 'text', value: '12, 18, 30' }],
    compute(v) {
      const nums = parse(v.nums), r = calc(nums);
      return { items: [{ label: 'HCF (GCD)', value: String(r.hcf) }, { label: 'LCM', value: String(r.lcm) }],
        table: { caption: 'Prime factors', columns: ['Number', 'Prime factors'], rows: nums.map(n => [String(n), factor(n)]) } };
    }
  };
  return { meta, spec, calc, parse, factor };
});
