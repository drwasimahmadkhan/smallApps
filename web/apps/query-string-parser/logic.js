(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'query-string-parser', name: 'Query String Parser', tagline: 'Break a URL into parts and query parameters',
    features: ['Protocol, host, path, hash and every parameter', 'Decodes %20 and + correctly', 'Shows repeated parameters', 'Flags common tracking parameters (utm_, fbclid)'] };
  const TRACKERS = /^(utm_[a-z]+|fbclid|gclid|dclid|msclkid|mc_eid|igshid|yclid|_hsenc|_hsmi|ref_src)$/i;
  function decode(s) { try { return decodeURIComponent(s.replace(/\+/g, ' ')); } catch (e) { return s; } }
  function parse(text) {
    let s = String(text || '').trim();
    if (!s) L.fail('Paste a URL or a query string.');
    let url = null;
    if (/^[a-z][a-z0-9+.-]*:\/\//i.test(s)) {
      try { url = new URL(s); } catch (e) { L.fail('This URL could not be read.'); }
    }
    const query = url ? url.search.slice(1) : s.replace(/^[^?]*\?/, '').replace(/#.*$/, '');
    const params = query ? query.split('&').filter(Boolean).map(p => { const i = p.indexOf('='); return i < 0 ? [decode(p), ''] : [decode(p.slice(0, i)), decode(p.slice(i + 1))]; }) : [];
    return { url, params };
  }
  function clean(url, params) {
    const keep = params.filter(([k]) => !TRACKERS.test(k));
    const q = keep.map(([k, v]) => encodeURIComponent(k) + (v === '' ? '' : '=' + encodeURIComponent(v))).join('&');
    return url.origin + url.pathname + (q ? '?' + q : '') + url.hash;
  }
  const spec = {
    inputs: [{ id: 'url', label: 'URL or query string', type: 'textarea', value: 'https://shop.example.com/search?q=winter+jacket&size=M&size=L&utm_source=newsletter#results' }],
    compute(v) {
      const { url, params } = parse(v.url);
      const items = [];
      if (url) {
        items.push({ label: 'Protocol', value: url.protocol.replace(':', '') }, { label: 'Host', value: url.hostname });
        if (url.port) items.push({ label: 'Port', value: url.port });
        items.push({ label: 'Path', value: decode(url.pathname) });
        if (url.hash) items.push({ label: 'Fragment', value: decode(url.hash.slice(1)) });
      }
      items.push({ label: 'Parameters', value: String(params.length) });
      const counts = {};
      params.forEach(([k]) => { counts[k] = (counts[k] || 0) + 1; });
      const trackers = params.filter(([k]) => TRACKERS.test(k)).map(([k]) => k);
      const out = { items, table: { columns: ['Name', 'Value', 'Note'], rows: params.map(([k, val]) => [k, val, TRACKERS.test(k) ? 'tracking' : counts[k] > 1 ? 'repeated' : '']) } };
      if (url && trackers.length) { out.text = clean(url, params); out.note = 'Link without tracking parameters shown below.'; }
      return out;
    }
  };
  return { meta, spec, parse, clean };
});
