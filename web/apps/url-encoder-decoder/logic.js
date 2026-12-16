(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'url-encoder-decoder', name: 'URL Encoder/Decoder', tagline: 'Percent-encode or decode URLs and query strings',
    features: ['Component or full-URL encoding', 'Decodes + as space for form data'] };
  function encode(s, full) {
    try { return full ? encodeURI(s) : encodeURIComponent(s); }
    catch (e) { L.fail('The text has a broken character (a lone half of an emoji pair) and cannot be encoded.'); }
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
      { id: 'scope', label: 'Encode as', type: 'select', value: 'component', options: [{ value: 'component', label: 'Query value / path part' }, { value: 'full', label: 'Whole URL (keep :/?&=)' }] },
      { id: 'plus', label: 'Treat + as space when decoding', type: 'checkbox', value: true },
      { id: 'input', label: 'Text', type: 'textarea', value: 'name=Ali Khan&city=Lahore' }
    ],
    compute(v) {
      if (v.mode !== 'encode' && v.mode !== 'decode') L.fail('Choose encode or decode.');
      const input = String(v.input === undefined ? '' : v.input);
      const out = v.mode === 'decode' ? decode(input, v.plus) : encode(input, v.scope === 'full');
      const twice = v.mode === 'decode' && /%[0-9A-Fa-f]{2}/.test(out);
      return { items: [{ label: 'Input length', value: String(input.length) }, { label: 'Output length', value: String(out.length) }, { label: 'Changed characters', value: String(changed(input, out, v.mode)) }],
        text: out, note: twice ? 'The result still contains %XX sequences: it was probably encoded twice. Decode it again.' : '' };
    }
  };
  return { meta, spec, encode, decode };
});
