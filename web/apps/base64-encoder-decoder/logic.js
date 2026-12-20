(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'base64-encoder-decoder', name: 'Base64 Encoder/Decoder', tagline: 'Encode or decode Base64 text safely with Unicode',
    features: ['Full Unicode (Urdu, emoji) support', 'URL-safe variant', 'Binary data shown as hex bytes', 'Accepts a pasted data: URL', 'Clear error for invalid input or wrong padding'] };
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
  /** Decode Base64 to text; binary data comes back as hex instead of failing. */
  function decodeAny(b64) {
    const bytes = decodeBytes(b64);
    try { return { text: new TextDecoder('utf-8', { fatal: true }).decode(bytes), binary: false, bytes: bytes.length }; }
    catch (e) { return { text: Array.from(bytes, x => x.toString(16).padStart(2, '0')).join(' '), binary: true, bytes: bytes.length }; }
  }
  function decode(b64) {
    const r = decodeAny(b64);
    if (r.binary) L.fail('Decoded bytes are not readable text (it may be a binary file).');
    return r.text;
  }
  function decodeBytes(b64) {
    let s = String(b64).replace(/\s+/g, '').replace(/^data:[^,]*;base64,/i, '').replace(/-/g, '+').replace(/_/g, '/');
    if (/[^A-Za-z0-9+/=]/.test(s)) L.fail('This is not valid Base64: it contains characters outside A–Z, a–z, 0–9, +, / and =.');
    const pad = (/=+$/.exec(s) || [''])[0].length;
    s = s.replace(/=+$/, '');
    if (s.includes('=')) L.fail('This is not valid Base64: = padding can only appear at the end.');
    if (pad && (pad > 2 || (s.length + pad) % 4 !== 0)) L.fail('This is not valid Base64: the = padding does not match the length (there should be 0, 1 or 2 so the total is a multiple of 4).');
    if (s.length % 4 === 1) L.fail('This is not valid Base64: the length is wrong.');
    const bytes = [];
    for (let i = 0; i < s.length; i += 4) {
      const c = [0, 1, 2, 3].map(k => (i + k < s.length ? ALPH.indexOf(s[i + k]) : 0));
      const n = (c[0] << 18) | (c[1] << 12) | (c[2] << 6) | c[3];
      bytes.push((n >> 16) & 255);
      if (i + 2 < s.length) bytes.push((n >> 8) & 255);
      if (i + 3 < s.length) bytes.push(n & 255);
    }
    return new Uint8Array(bytes);
  }
  const spec = {
    inputs: [
      { id: 'mode', label: 'Mode', type: 'select', value: 'encode', options: [{ value: 'encode', label: 'Encode text → Base64' }, { value: 'decode', label: 'Decode Base64 → text' }] },
      { id: 'urlsafe', label: 'URL-safe (- and _ , no padding)', type: 'checkbox', value: false },
      { id: 'input', label: 'Input', type: 'textarea', value: 'Assalam o Alaikum 👋' }
    ],
    compute(v) {
      if (v.mode === 'decode') {
        if (!String(v.input || '').trim()) L.fail('Paste some Base64 to decode.');
        const r = decodeAny(v.input);
        return { items: [{ label: 'Decoded size', value: r.bytes + ' bytes' }, { label: 'Content', value: r.binary ? 'Binary (shown as hex bytes)' : 'Text (UTF-8)' }, { label: r.binary ? 'Hex shown' : 'Characters', value: r.binary ? r.bytes + ' bytes' : String([...r.text].length) }],
          text: r.text, note: (/^\s*data:[^,]*;base64,/i.test(v.input) ? 'The data: URL prefix was removed before decoding. ' : '') + (r.binary ? 'These bytes are not readable text, so they are shown in hex.' : '') };
      }
      const out = encode(v.input || '', v.urlsafe);
      return { items: [{ label: 'Input size', value: utf8(v.input || '').length + ' bytes' }, { label: 'Base64 length', value: out.length + ' characters' }, { label: 'Variant', value: v.urlsafe ? 'URL-safe' : 'Standard' }], text: out };
    }
  };
  return { meta, spec, encode, decode, decodeAny };
});
