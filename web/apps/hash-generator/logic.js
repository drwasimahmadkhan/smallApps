(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'hash-generator', name: 'Hash Generator', tagline: 'SHA-1, SHA-256 and SHA-512 hashes of text',
    features: ['MD5, SHA-1, SHA-256, SHA-384, SHA-512 at once', 'UTF-8 text, hex or Base64 output', 'Paste an expected hash to check which one matches', 'Runs locally with the browser crypto API'] };
  const ALGOS = ['SHA-1', 'SHA-256', 'SHA-384', 'SHA-512'];
  function subtle() {
    const c = (typeof globalThis !== 'undefined' && globalThis.crypto) || null;
    if (!c || !c.subtle) L.fail('Your browser does not support secure hashing on this page. Open it over https or in a modern browser.');
    return c.subtle;
  }
  /** MD5 (RFC 1321) of a byte array, returned as 16 bytes. Subtle crypto has no MD5. */
  function md5(bytes) {
    const K = [], S = [7, 12, 17, 22, 7, 12, 17, 22, 7, 12, 17, 22, 7, 12, 17, 22, 5, 9, 14, 20, 5, 9, 14, 20, 5, 9, 14, 20, 5, 9, 14, 20,
      4, 11, 16, 23, 4, 11, 16, 23, 4, 11, 16, 23, 4, 11, 16, 23, 6, 10, 15, 21, 6, 10, 15, 21, 6, 10, 15, 21, 6, 10, 15, 21];
    for (let i = 0; i < 64; i++) K[i] = Math.floor(Math.abs(Math.sin(i + 1)) * 4294967296) >>> 0;
    const n = bytes.length, total = ((n + 8) >> 6) * 64 + 64;
    const m = new Uint8Array(total);
    m.set(bytes); m[n] = 0x80;
    const bits = n * 8;
    for (let i = 0; i < 8; i++) m[total - 8 + i] = Math.floor(bits / Math.pow(2, 8 * i)) & 255;
    let a0 = 0x67452301, b0 = 0xefcdab89, c0 = 0x98badcfe, d0 = 0x10325476;
    const W = new Array(16);
    for (let off = 0; off < total; off += 64) {
      for (let i = 0; i < 16; i++) W[i] = m[off + i * 4] | (m[off + i * 4 + 1] << 8) | (m[off + i * 4 + 2] << 16) | (m[off + i * 4 + 3] << 24);
      let A = a0, B = b0, C = c0, D = d0;
      for (let i = 0; i < 64; i++) {
        let F, g;
        if (i < 16) { F = (B & C) | (~B & D); g = i; }
        else if (i < 32) { F = (D & B) | (~D & C); g = (5 * i + 1) % 16; }
        else if (i < 48) { F = B ^ C ^ D; g = (3 * i + 5) % 16; }
        else { F = C ^ (B | ~D); g = (7 * i) % 16; }
        F = (F + A + K[i] + W[g]) | 0;
        A = D; D = C; C = B;
        B = (B + ((F << S[i]) | (F >>> (32 - S[i])))) | 0;
      }
      a0 = (a0 + A) | 0; b0 = (b0 + B) | 0; c0 = (c0 + C) | 0; d0 = (d0 + D) | 0;
    }
    const out = new Uint8Array(16);
    [a0, b0, c0, d0].forEach((w, j) => { for (let i = 0; i < 4; i++) out[j * 4 + i] = (w >>> (8 * i)) & 255; });
    return out.buffer;
  }
  function toHex(buf) { return Array.from(new Uint8Array(buf), b => b.toString(16).padStart(2, '0')).join(''); }
  function toB64(buf) { let s = ''; new Uint8Array(buf).forEach(b => { s += String.fromCharCode(b); }); return btoa(s); }
  async function hashAll(text, format) {
    const data = new TextEncoder().encode(String(text));
    const s = subtle();
    const show = buf => format === 'base64' ? toB64(buf) : format === 'HEX' ? toHex(buf).toUpperCase() : toHex(buf);
    const out = [{ algo: 'MD5', value: show(md5(data)), hex: toHex(md5(data)) }];
    for (const a of ALGOS) {
      const buf = await s.digest(a, data);
      out.push({ algo: a, value: show(buf), hex: toHex(buf) });
    }
    return out;
  }
  const spec = {
    inputs: [
      { id: 'text', label: 'Text', type: 'textarea', value: 'hello world' },
      { id: 'format', label: 'Output', type: 'select', value: 'hex', options: [{ value: 'hex', label: 'hex (lower case)' }, { value: 'HEX', label: 'HEX (upper case)' }, { value: 'base64', label: 'Base64' }] },
      { id: 'expected', label: 'Expected hash to check (optional)', type: 'text', value: '' }
    ],
    async compute(v) {
      if (!['hex', 'HEX', 'base64'].includes(v.format)) L.fail('Choose an output format.');
      const rows = await hashAll(v.text === undefined ? '' : v.text, v.format);
      const items = rows.map(r => ({ label: r.algo, value: r.value }));
      const exp = String(v.expected || '').trim();
      if (exp) {
        const hit = rows.find(r => r.hex === exp.toLowerCase() || r.value === exp);
        items.unshift({ label: 'Expected hash', value: hit ? 'Matches ' + hit.algo : 'Does not match any of these hashes', highlight: true });
      }
      return { items, highlightFirst: false,
        note: 'MD5 and SHA-1 are shown for checking old files only; do not use them for security.' };
    }
  };
  return { meta, spec, hashAll, md5, toHex };
});
