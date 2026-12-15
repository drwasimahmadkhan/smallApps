(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'jwt-decoder', name: 'JWT Decoder', tagline: 'Read JWT header and payload with expiry check',
    features: ['Decodes header and payload locally', 'Shows issued, not-before and expiry times', 'Never sends your token anywhere'] };
  function b64urlDecode(s) {
    let b = s.replace(/-/g, '+').replace(/_/g, '/');
    while (b.length % 4) b += '=';
    let bin;
    if (typeof atob === 'function') bin = atob(b); else bin = Buffer.from(b, 'base64').toString('binary');
    const bytes = Uint8Array.from(bin, c => c.charCodeAt(0));
    return new TextDecoder().decode(bytes);
  }
  function decode(token) {
    const parts = String(token).trim().split('.');
    if (parts.length !== 3) L.fail('A JWT has three parts separated by dots.');
    let header, payload;
    try { header = JSON.parse(b64urlDecode(parts[0])); payload = JSON.parse(b64urlDecode(parts[1])); }
    catch (e) { L.fail('The header or payload is not valid Base64url JSON.'); }
    return { header, payload, signature: parts[2] };
  }
  function timeInfo(payload, nowSec) {
    const out = [];
    const fmtT = s => new Date(s * 1000).toISOString().replace('.000Z', 'Z');
    if (payload.iat) out.push({ label: 'Issued at (UTC)', value: fmtT(payload.iat) });
    if (payload.nbf) out.push({ label: 'Not before (UTC)', value: fmtT(payload.nbf) });
    if (payload.exp) out.push({ label: 'Expires (UTC)', value: fmtT(payload.exp) });
    let status = 'No expiry claim';
    if (payload.exp) status = payload.exp < nowSec ? 'Expired' : 'Not expired';
    if (payload.nbf && payload.nbf > nowSec) status = 'Not yet valid';
    return { status, out };
  }
  const SAMPLE = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIiwibmFtZSI6IkpvaG4gRG9lIiwiaWF0IjoxNTE2MjM5MDIyfQ.SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c';
  const spec = {
    inputs: [{ id: 'token', label: 'JWT', type: 'textarea', rows: 5, value: SAMPLE }],
    compute(v) {
      const d = decode(v.token);
      const t = timeInfo(d.payload, Math.floor(Date.now() / 1000));
      return {
        items: [{ label: 'Status', value: t.status }, { label: 'Algorithm', value: String(d.header.alg || '—') }].concat(t.out),
        text: 'Header\n' + JSON.stringify(d.header, null, 2) + '\n\nPayload\n' + JSON.stringify(d.payload, null, 2),
        note: 'The signature is not verified here: that needs the secret or public key.'
      };
    }
  };
  return { meta, spec, decode, timeInfo };
});
