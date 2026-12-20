(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'ratio-calculator', name: 'Ratio Calculator', tagline: 'Simplify and scale ratios',
    features: ['Ratios with two or more parts, whole numbers or decimals (1.5 : 2.25 = 2 : 3)', 'Simplest whole-number form, 1 : x form and each part\'s share in percent', 'Share an amount in a ratio, to the paisa, with shares that add up exactly', 'Scale the ratio so one part equals a number you choose'] };

  const DEC = /^\+?(?:\d{1,3}(?:,\d{3})+|\d+)?(?:\.\d*)?$/;
  function amount(value, label, opts) {
    const s = String(value === undefined || value === null ? '' : value).trim();
    if (s === '') L.fail(`Enter ${label}.`);
    if (!DEC.test(s) || !/\d/.test(s)) L.fail(`Enter a valid number for ${label} (like 5000 or 2.5).`);
    return L.num(s, label, opts);
  }
  const abs = x => (x < 0n ? -x : x);
  function gcd(a, b) { a = abs(a); b = abs(b); while (b) [a, b] = [b, a % b]; return a; }

  /** "12:18:30" -> parts as text, plus exact whole-number form (BigInt) in lowest terms. */
  function parseRatio(text) {
    const s = String(text === undefined || text === null ? '' : text).trim();
    if (!s) L.fail('Enter a ratio such as 2:3 or 12 : 18 : 30.');
    const parts = s.split(/\s*(?::|\bto\b)\s*/i).map(p => p.trim());
    if (parts.length < 2) L.fail('A ratio needs at least two parts separated by a colon, like 2:3.');
    if (parts.length > 10) L.fail('Use at most 10 parts.');
    const dec = parts.map((p, i) => {
      if (!/^\d{1,9}(?:\.\d{1,6})?$|^\.\d{1,6}$/.test(p)) L.fail(`Part ${i + 1} ("${p.slice(0, 20)}") must be a number that is not negative, with at most 9 digits before and 6 after the decimal point.`);
      return p;
    });
    const places = Math.max.apply(null, dec.map(p => (p.split('.')[1] || '').length));
    const ints = dec.map(p => { const [a, b = ''] = p.split('.'); return BigInt((a || '0') + b.padEnd(places, '0')); });
    if (ints.every(x => x === 0n)) L.fail('At least one part must be more than 0.');
    const g = ints.reduce((a, b) => gcd(a, b), 0n);
    return { parts: dec.map(Number), simple: ints.map(x => x / g) };
  }

  /** Split `total` (to 2 decimals) in the ratio; largest remainders get the leftover paisa so shares add up exactly. */
  function share(total, simple) {
    const cents = BigInt(Math.round(total * 100));
    const S = simple.reduce((a, b) => a + b, 0n);
    const base = simple.map(p => cents * p / S);
    const rem = simple.map((p, i) => ({ i, r: cents * p - base[i] * S }));
    let left = cents - base.reduce((a, b) => a + b, 0n);
    rem.sort((a, b) => (b.r > a.r ? 1 : b.r < a.r ? -1 : a.i - b.i));
    for (let k = 0; left > 0n; k++, left--) base[rem[k].i] += 1n;
    return base.map(c => Number(c) / 100);
  }

  const MODES = { simplify: 'Just simplify', share: 'Share an amount in this ratio', scale: 'Scale so one part equals a value' };
  const spec = {
    inputs: [
      { id: 'ratio', label: 'Ratio', type: 'text', value: '12 : 18 : 30', placeholder: '2:3 or 1.5 : 2.25' },
      { id: 'mode', label: 'Then', type: 'select', value: 'share', options: Object.keys(MODES).map(k => ({ value: k, label: MODES[k] })) },
      { id: 'value', label: 'Amount to share, or the new value of the part', type: 'number', value: '50000' },
      { id: 'part', label: 'Which part to scale (1 = first)', type: 'number', value: '1' }
    ],
    compute(v) {
      const mode = String(v.mode || 'simplify');
      if (!Object.hasOwn(MODES, mode)) L.fail('Choose what to do with the ratio.');
      const r = parseRatio(v.ratio);
      const sum = r.simple.reduce((a, b) => a + b, 0n);
      const f = x => L.fmtSmart(x, 6);
      const items = [{ label: 'Simplest form', value: r.simple.join(' : ') }];
      const first = r.parts[0];
      items.push({ label: '1 : x form', value: first > 0 ? r.parts.map(p => f(L.round(p / first, 4))).join(' : ') : 'Not possible: the first part is 0' });
      items.push({ label: 'Share of the whole', value: r.simple.map(p => L.pct(Number(p) / Number(sum) * 100, 2)).join(' / ') });
      let rows = r.simple.map((p, i) => [`Part ${i + 1}`, r.parts[i] === undefined ? '' : f(r.parts[i]), String(p), L.pct(Number(p) / Number(sum) * 100, 2)]);
      let columns = ['Part', 'As entered', 'Simplest', 'Share'];
      if (mode === 'share') {
        const total = amount(v.value, 'the amount to share', { min: 0, max: 1e12 });
        const s = share(total, r.simple);
        items.unshift({ label: `${L.fmt(total)} shared ${r.simple.join(' : ')}`, value: s.map(x => L.fmt(x)).join(' / ') });
        columns = columns.concat('Amount');
        rows = rows.map((row, i) => row.concat(L.fmt(s[i])));
      } else if (mode === 'scale') {
        const ps = String(v.part === undefined || v.part === null ? '' : v.part).trim();
        if (!/^\d+$/.test(ps)) L.fail('Which part must be a whole number, like 1 for the first part.');
        const k = L.num(ps, 'Which part', { min: 1, max: r.parts.length, integer: true });
        const target = amount(v.value, 'the new value of the part', { min: 0, max: 1e12 });
        if (r.parts[k - 1] === 0) L.fail(`Part ${k} is 0, so it cannot be scaled to ${f(target)}. Pick another part.`);
        const factor = target / r.parts[k - 1];
        const scaled = r.parts.map(p => L.round(p * factor, 6));
        items.unshift({ label: `Scaled so part ${k} = ${f(target)}`, value: scaled.map(f).join(' : ') });
        columns = columns.concat('Scaled');
        rows = rows.map((row, i) => row.concat(f(scaled[i])));
      }
      return { items, table: { columns, rows },
        note: mode === 'share' ? 'Amounts are rounded to 2 decimals; any leftover paisa goes to the parts with the largest fractions, so the shares always add up to the total.' : 'Ratios compare sizes: 12 : 18 : 30 and 2 : 3 : 5 describe the same split.' };
    }
  };
  return { meta, spec, parseRatio, share };
});
