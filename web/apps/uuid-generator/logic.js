(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'uuid-generator', name: 'UUID Generator', tagline: 'Generate v4 UUIDs in bulk', features: ['Cryptographically random v4 UUIDs', 'Time-ordered v7 UUIDs for database keys', 'Up to 1000 at once', 'Upper case or no hyphens options'] };
  function uuid4(rand) {
    const b = new Array(16);
    for (let i = 0; i < 16; i++) b[i] = Math.floor(rand() * 256);
    b[6] = (b[6] & 0x0f) | 0x40; b[8] = (b[8] & 0x3f) | 0x80;
    const h = b.map(x => x.toString(16).padStart(2, '0')).join('');
    return `${h.slice(0, 8)}-${h.slice(8, 12)}-${h.slice(12, 16)}-${h.slice(16, 20)}-${h.slice(20)}`;
  }
  /** RFC 9562 v7: 48-bit Unix time in ms, version 7, variant 10, rest random. */
  function uuid7(rand, ms) {
    const b = new Array(16);
    let t = Math.floor(ms);
    for (let i = 5; i >= 0; i--) { b[i] = t % 256; t = Math.floor(t / 256); }
    for (let i = 6; i < 16; i++) b[i] = Math.floor(rand() * 256);
    b[6] = (b[6] & 0x0f) | 0x70; b[8] = (b[8] & 0x3f) | 0x80;
    const h = b.map(x => x.toString(16).padStart(2, '0')).join('');
    return `${h.slice(0, 8)}-${h.slice(8, 12)}-${h.slice(12, 16)}-${h.slice(16, 20)}-${h.slice(20)}`;
  }
  function make(count, upper, noHyphen, rand, version, ms) {
    const out = [];
    const now = ms === undefined ? Date.now() : ms;
    for (let i = 0; i < count; i++) {
      // v7 ids made in the same millisecond still sort in creation order
      let u = version === '7' ? uuid7(rand, now + i) : uuid4(rand);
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
      { id: 'version', label: 'Version', type: 'select', value: '4', options: [{ value: '4', label: 'v4 (random)' }, { value: '7', label: 'v7 (time-ordered)' }] },
      { id: 'upper', label: 'Upper case', type: 'checkbox', value: false },
      { id: 'nohyphen', label: 'Remove hyphens', type: 'checkbox', value: false }
    ],
    compute(v) {
      const n = L.num(v.count, 'How many', { integer: true, min: 1, max: 1000 });
      const ver = v.version === undefined ? '4' : String(v.version);
      if (ver !== '4' && ver !== '7') L.fail('Choose UUID version 4 or 7.');
      const list = make(n, v.upper, v.nohyphen, L.rng(), ver);
      return { items: [{ label: 'Generated', value: String(list.length) }, { label: 'Version', value: 'v' + ver }, { label: 'Format', value: (v.upper ? 'upper case' : 'lower case') + (v.nohyphen ? ', no hyphens' : ', with hyphens') }],
        text: list.join('\n'), filename: 'uuids.txt' };
    }
  };
  return { meta, spec, uuid4, uuid7, make };
});
