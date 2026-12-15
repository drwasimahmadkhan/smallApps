(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'hash-generator', name: 'Hash Generator', tagline: 'SHA-1, SHA-256 and SHA-512 hashes of text',
    features: ['SHA-1, SHA-256, SHA-384, SHA-512 at once', 'UTF-8 text, hex or Base64 output', 'Runs locally with the browser crypto API'] };
  const ALGOS = ['SHA-1', 'SHA-256', 'SHA-384', 'SHA-512'];
  function subtle() {
    const c = (typeof globalThis !== 'undefined' && globalThis.crypto) || null;
    if (!c || !c.subtle) L.fail('Your browser does not support secure hashing on this page. Open it over https or in a modern browser.');
    return c.subtle;
  }
  function toHex(buf) { return Array.from(new Uint8Array(buf), b => b.toString(16).padStart(2, '0')).join(''); }
  function toB64(buf) { let s = ''; new Uint8Array(buf).forEach(b => { s += String.fromCharCode(b); }); return btoa(s); }
  async function hashAll(text, format) {
    const data = new TextEncoder().encode(String(text));
    const s = subtle();
    const out = [];
    for (const a of ALGOS) {
      const buf = await s.digest(a, data);
      out.push({ algo: a, value: format === 'base64' ? toB64(buf) : format === 'HEX' ? toHex(buf).toUpperCase() : toHex(buf) });
    }
    return out;
  }
  const spec = {
    inputs: [
      { id: 'text', label: 'Text', type: 'textarea', value: 'hello world' },
      { id: 'format', label: 'Output', type: 'select', value: 'hex', options: [{ value: 'hex', label: 'hex (lower case)' }, { value: 'HEX', label: 'HEX (upper case)' }, { value: 'base64', label: 'Base64' }] }
    ],
    async compute(v) {
      const rows = await hashAll(v.text, v.format);
      return { items: rows.map(r => ({ label: r.algo, value: r.value })), highlightFirst: false,
        note: 'SHA-1 is shown for checking old files only; do not use it for security.' };
    }
  };
  return { meta, spec, hashAll };
});
