(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'base64-encoder-decoder', name: 'Base64 Encoder/Decoder', tagline: 'Encode or decode Base64 text safely with Unicode',
    features: ['Full Unicode (Urdu, emoji) support', 'URL-safe variant', 'Clear error for invalid input'] };
  const ALPH = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/';
  function utf8(s) { return new TextEncoder().encode(s); }
  function encode(text, urlSafe) {
    const b = utf8(text); let out = '';
    for (let i = 0; i < b.length; i += 3) {
      const n = (b[i] << 16) | ((b[i + 1] || 0) << 8) | (b[i + 2] || 0);
      out += ALPH[(n >> 18) & 63] + ALPH[(n >> 12) & 63] + (i + 1 < b.length ? ALPH[(n >> 6) & 63] : '=') + (i + 2 < b.length ? ALPH[n & 63] : '=');
    }
    return urlSafe ? out.replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '') : out;
  }
  function decode(b64) {
    let s = String(b64).replace(/\s+/g, '').replace(/-/g, '+').replace(/_/g, '/');
    if (/[^A-Za-z0-9+/=]/.test(s)) L.fail('This is not valid Base64: it contains characters outside A–Z, a–z, 0–9, +, / and =.');
    s = s.replace(/=+$/, '');
    if (s.length % 4 === 1) L.fail('This is not valid Base64: the length is wrong.');
    const bytes = [];
    for (let i = 0; i < s.length; i += 4) {
      const c = [0, 1, 2, 3].map(k => (i + k < s.length ? ALPH.indexOf(s[i + k]) : 0));
      const n = (c[0] << 18) | (c[1] << 12) | (c[2] << 6) | c[3];
      bytes.push((n >> 16) & 255);
      if (i + 2 < s.length) bytes.push((n >> 8) & 255);
      if (i + 3 < s.length) bytes.push(n & 255);
    }
    try { return new TextDecoder('utf-8', { fatal: true }).decode(new Uint8Array(bytes)); }
    catch (e) { L.fail('Decoded bytes are not readable text (it may be a binary file).'); }
  }
  const spec = {
    inputs: [
      { id: 'mode', label: 'Mode', type: 'select', value: 'encode', options: [{ value: 'encode', label: 'Encode text → Base64' }, { value: 'decode', label: 'Decode Base64 → text' }] },
      { id: 'urlsafe', label: 'URL-safe (- and _ , no padding)', type: 'checkbox', value: false },
      { id: 'input', label: 'Input', type: 'textarea', value: 'Assalam o Alaikum 👋' }
    ],
    compute(v) { return { text: v.mode === 'decode' ? decode(v.input) : encode(v.input, v.urlsafe) }; }
  };
  return { meta, spec, encode, decode };
});
