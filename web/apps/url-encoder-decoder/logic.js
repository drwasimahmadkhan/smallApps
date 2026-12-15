(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'url-encoder-decoder', name: 'URL Encoder/Decoder', tagline: 'Percent-encode or decode URLs and query strings',
    features: ['Component or full-URL encoding', 'Decodes + as space for form data'] };
  function encode(s, full) { return full ? encodeURI(s) : encodeURIComponent(s); }
  function decode(s, plusAsSpace) {
    try { return decodeURIComponent(plusAsSpace ? s.replace(/\+/g, ' ') : s); }
    catch (e) { L.fail('The text has a broken % sequence (like %E0%A4) and cannot be decoded.'); }
  }
  const spec = {
    inputs: [
      { id: 'mode', label: 'Mode', type: 'select', value: 'encode', options: [{ value: 'encode', label: 'Encode' }, { value: 'decode', label: 'Decode' }] },
      { id: 'scope', label: 'Encode as', type: 'select', value: 'component', options: [{ value: 'component', label: 'Query value / path part' }, { value: 'full', label: 'Whole URL (keep :/?&=)' }] },
      { id: 'plus', label: 'Treat + as space when decoding', type: 'checkbox', value: true },
      { id: 'input', label: 'Text', type: 'textarea', value: 'name=Ali Khan&city=Lahore' }
    ],
    compute(v) { return { text: v.mode === 'decode' ? decode(v.input, v.plus) : encode(v.input, v.scope === 'full') }; }
  };
  return { meta, spec, encode, decode };
});
