(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'uuid-generator', name: 'UUID Generator', tagline: 'Generate v4 UUIDs in bulk', features: ['Cryptographically random v4 UUIDs', 'Up to 1000 at once', 'Upper case or no hyphens options'] };
  function uuid4(rand) {
    const b = new Array(16);
    for (let i = 0; i < 16; i++) b[i] = Math.floor(rand() * 256);
    b[6] = (b[6] & 0x0f) | 0x40; b[8] = (b[8] & 0x3f) | 0x80;
    const h = b.map(x => x.toString(16).padStart(2, '0')).join('');
    return `${h.slice(0, 8)}-${h.slice(8, 12)}-${h.slice(12, 16)}-${h.slice(16, 20)}-${h.slice(20)}`;
  }
  function make(count, upper, noHyphen, rand) {
    const out = [];
    for (let i = 0; i < count; i++) {
      let u = uuid4(rand);
      if (noHyphen) u = u.replace(/-/g, '');
      if (upper) u = u.toUpperCase();
      out.push(u);
    }
    return out;
  }
  const spec = {
    button: 'Generate',
    inputs: [
      { id: 'count', label: 'How many', type: 'number', value: '5' },
      { id: 'upper', label: 'Upper case', type: 'checkbox', value: false },
      { id: 'nohyphen', label: 'Remove hyphens', type: 'checkbox', value: false }
    ],
    compute(v) {
      const n = L.num(v.count, 'How many', { integer: true, min: 1, max: 1000 });
      return { text: make(n, v.upper, v.nohyphen, L.rng()).join('\n'), filename: 'uuids.txt' };
    }
  };
  return { meta, spec, uuid4, make };
});
