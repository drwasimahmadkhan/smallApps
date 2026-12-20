(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'uuid-generator', name: 'UUID Generator', tagline: 'Generate v4 UUIDs in bulk', features: ['Cryptographically random v4 UUIDs', 'Time-ordered v7 UUIDs for database keys (all share the real time, with a counter so they sort in order)', 'Up to 1000 at once', 'Upper case or no hyphens options', 'Check a UUID: its version, variant and, for v1 and v7, the time inside it'] };
  const byte = rand => L.randInt(rand, 0, 255);
  function uuid4(rand) {
    const b = new Array(16);
    for (let i = 0; i < 16; i++) b[i] = byte(rand);
    b[6] = (b[6] & 0x0f) | 0x40; b[8] = (b[8] & 0x3f) | 0x80;
    const h = b.map(x => x.toString(16).padStart(2, '0')).join('');
    return `${h.slice(0, 8)}-${h.slice(8, 12)}-${h.slice(12, 16)}-${h.slice(16, 20)}-${h.slice(20)}`;
  }
  /**
   * RFC 9562 v7: 48-bit Unix time in ms, version 7, a 12-bit counter (rand_a,
   * the RFC's "fixed-length dedicated counter" method, so ids made in the same
   * millisecond still sort in order), variant 10, then 62 random bits.
   */
  function uuid7(rand, ms, counter) {
    const b = new Array(16);
    let t = Math.floor(ms);
    for (let i = 5; i >= 0; i--) { b[i] = t % 256; t = Math.floor(t / 256); }
    for (let i = 6; i < 16; i++) b[i] = byte(rand);
    const c = counter === undefined ? L.randInt(rand, 0, 4095) : counter;
    b[6] = 0x70 | (c >> 8); b[7] = c & 0xff; b[8] = (b[8] & 0x3f) | 0x80;
    const h = b.map(x => x.toString(16).padStart(2, '0')).join('');
    return `${h.slice(0, 8)}-${h.slice(8, 12)}-${h.slice(12, 16)}-${h.slice(16, 20)}-${h.slice(20)}`;
  }
  function make(count, upper, noHyphen, rand, version, ms) {
    const out = [];
    const now = ms === undefined ? Date.now() : ms;
    // v7: every id carries the real time; the counter starts at a random value below 2048 so up to 1000 more still fit in 12 bits.
    const start = version === '7' ? L.randInt(rand, 0, 2047) : 0;
    for (let i = 0; i < count; i++) {
      let u = version === '7' ? uuid7(rand, now, start + i) : uuid4(rand);
      if (noHyphen) u = u.replace(/-/g, '');
      if (upper) u = u.toUpperCase();
      out.push(u);
    }
    return out;
  }
  /** What a UUID says about itself. */
  function inspect(text) {
    const h = String(text || '').trim().replace(/^urn:uuid:/i, '').replace(/^\{|\}$/g, '');
    if (!/^[0-9a-f]{8}-?[0-9a-f]{4}-?[0-9a-f]{4}-?[0-9a-f]{4}-?[0-9a-f]{12}$/i.test(h)) L.fail('That is not a UUID: it should be 32 hex digits, like 0190a1b2-c3d4-7e5f-8a9b-0c1d2e3f4a5b.');
    const x = h.replace(/-/g, '').toLowerCase();
    if (/^0+$/.test(x)) return { version: 'nil UUID (all zeros)', variant: '—', time: null };
    if (/^f+$/.test(x)) return { version: 'max UUID (all ones)', variant: '—', time: null };
    const ver = parseInt(x[12], 16), v8 = parseInt(x[16], 16);
    const variant = v8 < 8 ? 'NCS (old, reserved)' : v8 < 12 ? 'RFC 9562 (the standard one)' : v8 < 14 ? 'Microsoft (old GUID)' : 'reserved for the future';
    let time = null;
    if (v8 >= 8 && v8 < 12) {
      if (ver === 7) time = parseInt(x.slice(0, 12), 16);
      if (ver === 1) time = Number(((BigInt('0x' + x.slice(13, 16)) << 48n) | (BigInt('0x' + x.slice(8, 12)) << 32n) | BigInt('0x' + x.slice(0, 8))) / 10000n) - 12219292800000;
    }
    const names = { 1: 'v1 (time and MAC address)', 2: 'v2 (DCE security)', 3: 'v3 (MD5 name-based)', 4: 'v4 (random)', 5: 'v5 (SHA-1 name-based)', 6: 'v6 (reordered time)', 7: 'v7 (Unix time-ordered)', 8: 'v8 (custom)' };
    return { version: names[ver] || `unknown version ${ver}`, variant, time: time !== null && Math.abs(time) <= 8.64e15 ? new Date(time).toISOString() : null };
  }
  const spec = {
    button: 'Generate',
    inputs: [
      { id: 'count', label: 'How many', type: 'number', value: '5' },
      { id: 'version', label: 'Version', type: 'select', value: '4', options: [{ value: '4', label: 'v4 (random)' }, { value: '7', label: 'v7 (time-ordered)' }] },
      { id: 'upper', label: 'Upper case', type: 'checkbox', value: false },
      { id: 'nohyphen', label: 'Remove hyphens', type: 'checkbox', value: false },
      { id: 'check', label: 'Check a UUID (optional)', type: 'text', value: '', wide: true }
    ],
    compute(v) {
      const n = L.num(v.count, 'How many', { integer: true, min: 1, max: 1000 });
      const ver = v.version === undefined ? '4' : String(v.version);
      if (ver !== '4' && ver !== '7') L.fail('Choose UUID version 4 or 7.');
      const list = make(n, v.upper, v.nohyphen, L.rng(), ver);
      const items = [{ label: 'Generated', value: String(list.length) }, { label: 'Version', value: 'v' + ver }, { label: 'Format', value: (v.upper ? 'upper case' : 'lower case') + (v.nohyphen ? ', no hyphens' : ', with hyphens') }];
      if (String(v.check || '').trim()) {
        const c = inspect(v.check);
        items.push({ label: 'Checked UUID: version', value: c.version }, { label: 'Checked UUID: variant', value: c.variant });
        if (c.time) items.push({ label: 'Checked UUID: time inside (UTC)', value: c.time });
      }
      return { items,
        text: list.join('\n'), filename: 'uuids.txt' };
    }
  };
  return { meta, spec, uuid4, uuid7, make, inspect };
});
