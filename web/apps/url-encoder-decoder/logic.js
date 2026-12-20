(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'url-encoder-decoder', name: 'URL Encoder/Decoder', tagline: 'Percent-encode or decode URLs and query strings',
    features: ['Encode a query value or path part, a whole URL, or form data (spaces as +)', 'Decodes + as space for form data', 'Lists the parameters of a query string, decoded', 'Warns when text looks encoded twice'] };
  const SCOPES = { component: 'Query value / path part', full: 'Whole URL (keep :/?&=)', form: 'Form data (space as +)' };
  const MAX = 2000000;
  /** scope: 'component' (encodeURIComponent), 'full' (encodeURI) or 'form' (HTML form encoding: also ! ' ( ) ~, and + for space). */
  function encode(s, scope) {
    const sc = scope === true ? 'full' : scope || 'component';
    try {
      if (sc === 'full') return encodeURI(s);
      const c = encodeURIComponent(s);
      return sc === 'form' ? c.replace(/[!'()~]/g, ch => '%' + ch.charCodeAt(0).toString(16).toUpperCase()).replace(/%20/g, '+') : c;
    } catch (e) { L.fail('The text has a broken character (a lone half of an emoji pair) and cannot be encoded.'); }
  }
  /** name/value pairs of the query part of a URL or a bare query string. */
  function params(text, plusAsSpace) {
    const t = String(text).trim();
    const q = t.includes('?') ? t.slice(t.indexOf('?') + 1) : t;
    const body = q.split('#')[0];
    if (!body.includes('=')) return [];
    return body.split('&').filter(Boolean).map(p => {
      const i = p.indexOf('=');
      return i < 0 ? [decode(p, plusAsSpace), ''] : [decode(p.slice(0, i), plusAsSpace), decode(p.slice(i + 1), plusAsSpace)];
    });
  }
  function decode(s, plusAsSpace) {
    try { return decodeURIComponent(plusAsSpace ? s.replace(/\+/g, ' ') : s); }
    catch (e) { L.fail('The text has a broken % sequence (like %E0%A4) and cannot be decoded.'); }
  }
  /** How many %XX sequences the encoding added or the decoding removed. */
  function changed(input, out, mode) { return ((mode === 'decode' ? input : out).match(/%[0-9A-Fa-f]{2}/g) || []).length; }
  const spec = {
    inputs: [
      { id: 'mode', label: 'Mode', type: 'select', value: 'encode', options: [{ value: 'encode', label: 'Encode' }, { value: 'decode', label: 'Decode' }] },
      { id: 'scope', label: 'Encode as', type: 'select', value: 'component', options: Object.keys(SCOPES).map(k => ({ value: k, label: SCOPES[k] })) },
      { id: 'plus', label: 'Treat + as space when decoding', type: 'checkbox', value: true },
      { id: 'input', label: 'Text', type: 'textarea', value: 'name=Ali Khan&city=Lahore' }
    ],
    compute(v) {
      if (v.mode !== 'encode' && v.mode !== 'decode') L.fail('Choose encode or decode.');
      const scope = String(v.scope === undefined ? 'component' : v.scope);
      L.choice(SCOPES, scope, 'encoding type');
      const input = String(v.input === undefined ? '' : v.input);
      if (input.length > MAX) L.fail('The text is too long (2 million characters at most).');
      const out = v.mode === 'decode' ? decode(input, v.plus) : encode(input, scope);
      const twice = v.mode === 'decode' && /%[0-9A-Fa-f]{2}/.test(out);
      const pairs = v.mode === 'decode' ? params(input, v.plus) : [];
      return { items: [{ label: 'Input length', value: String(input.length) }, { label: 'Output length', value: String(out.length) }, { label: v.mode === 'decode' ? 'Percent codes decoded (%XX)' : 'Percent codes added (%XX)', value: String(changed(input, out, v.mode)) }],
        text: out, table: pairs.length ? { caption: 'Query parameters', columns: ['Name', 'Value'], rows: pairs } : undefined,
        note: twice ? 'The result still contains %XX sequences: it was probably encoded twice. Decode it again.' : '' };
    }
  };
  return { meta, spec, encode, decode, params };
});
