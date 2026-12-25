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
    const parts = String(token).trim().replace(/^bearer\s+/i, '').replace(/\s+/g, '').split('.');
    if (parts.length === 5) L.fail('This looks like an encrypted token (JWE, five parts). Its payload cannot be read without the key.');
    if (parts.length !== 3) L.fail('A JWT has three parts separated by dots.');
    let header, payload;
    try { header = JSON.parse(b64urlDecode(parts[0])); payload = JSON.parse(b64urlDecode(parts[1])); }
    catch (e) { L.fail('The header or payload is not valid Base64url JSON.'); }
    if (!header || typeof header !== 'object' || Array.isArray(header)) L.fail('The header is not a JSON object, so this is not a JWT.');
    return { header, payload, signature: parts[2] };
  }
  /** "2 days 3 h", "5 min" etc. for a span in seconds. */
  function span(sec) {
    const s = Math.abs(Math.round(sec));
    const d = Math.floor(s / 86400), h = Math.floor(s % 86400 / 3600), m = Math.floor(s % 3600 / 60);
    if (d) return `${d} day${d === 1 ? '' : 's'}${h ? ' ' + h + ' h' : ''}`;
    if (h) return `${h} h${m ? ' ' + m + ' min' : ''}`;
    if (m) return `${m} min`;
    return `${s} s`;
  }
  /** Claims must be NumericDate seconds; anything else is shown but not trusted. */
  function timeInfo(payload, nowSec, leeway) {
    const out = [];
    const lw = leeway || 0;
    const ok = x => typeof x === 'number' && Number.isFinite(x) && Math.abs(x) < 8.64e12;
    const fmtT = s => new Date(s * 1000).toISOString().replace('.000Z', 'Z');
    const show = (k, label) => { if (payload[k] !== undefined) out.push({ label, value: ok(payload[k]) ? fmtT(payload[k]) : 'invalid (' + JSON.stringify(payload[k]) + ')' }); };
    show('iat', 'Issued at (UTC)'); show('nbf', 'Not before (UTC)'); show('exp', 'Expires (UTC)');
    let status = 'No expiry claim';
    if (payload.exp !== undefined) {
      if (!ok(payload.exp)) status = 'Expiry claim is not a valid time';
      else if (payload.exp + lw <= nowSec) { status = 'Expired'; out.push({ label: 'Expired', value: span(nowSec - payload.exp) + ' ago' }); }
      else { status = 'Not expired'; out.push({ label: 'Time left', value: span(payload.exp - nowSec) }); }
    }
    if (ok(payload.nbf) && payload.nbf - lw > nowSec) status = 'Not yet valid';
    return { status, out };
  }
  const SAMPLE = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIiwibmFtZSI6IkpvaG4gRG9lIiwiaWF0IjoxNTE2MjM5MDIyfQ.SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c';
  const spec = {
    inputs: [
      { id: 'token', label: 'JWT', type: 'textarea', rows: 5, value: SAMPLE, noSave: true },
      { id: 'at', label: 'Check validity at (UTC, empty = now)', type: 'datetime-local', value: '' },
      { id: 'leeway', label: 'Allowed clock skew (seconds)', type: 'number', value: '0' }
    ],
    compute(v) {
      if (!String(v.token || '').trim()) L.fail('Paste a JWT to decode.');
      const d = decode(v.token);
      if (!d.payload || typeof d.payload !== 'object' || Array.isArray(d.payload)) L.fail('The payload is not a JSON object, so this is not a JWT.');
      let now = Math.floor(Date.now() / 1000);
      if (String(v.at || '').trim()) {
        const m = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})(?::(\d{2}))?$/.exec(String(v.at).trim());
        if (!m) L.fail('Enter the check time as YYYY-MM-DDTHH:MM.');
        L.parseDate(`${m[1]}-${m[2]}-${m[3]}`, 'The check date', { minYear: 1970, maxYear: 9999 });
        if (+m[4] > 23 || +m[5] > 59 || +(m[6] || 0) > 59) L.fail('The check time is not a real time of day.');
        now = Date.UTC(+m[1], +m[2] - 1, +m[3], +m[4], +m[5], +(m[6] || 0)) / 1000;
      }
      const leeway = String(v.leeway === undefined ? '' : v.leeway).trim() === '' ? 0 : L.num(v.leeway, 'Clock skew', { min: 0, max: 86400 });
      const t = timeInfo(d.payload, now, leeway);
      return {
        items: [{ label: 'Status', value: t.status }, { label: 'Algorithm', value: String(d.header.alg || '—') }].concat(t.out),
        text: 'Header\n' + JSON.stringify(d.header, null, 2) + '\n\nPayload\n' + JSON.stringify(d.payload, null, 2),
        note: 'The signature is not verified here: that needs the secret or public key.'
      };
    }
  };
  return { meta, spec, decode, timeInfo, span };
});
