(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'query-string-parser', name: 'Query String Parser', tagline: 'Break a URL into parts and query parameters',
    features: ['Protocol, host, path, hash and every parameter', 'Decodes %20 and + correctly', 'Shows repeated parameters', 'Flags common tracking parameters (utm_, fbclid)'] };
  const TRACKERS = /^(utm_[a-z]+|fbclid|gclid|gbraid|wbraid|dclid|msclkid|mc_eid|igshid|yclid|ttclid|twclid|li_fat_id|mkt_tok|srsltid|_hsenc|_hsmi|ref_src)$/i;
  // In a query, + means a space; in a path or fragment it is a real plus sign.
  function decode(s) { try { return decodeURIComponent(s.replace(/\+/g, ' ')); } catch (e) { return s; } }
  function decodePath(s) { try { return decodeURIComponent(s); } catch (e) { return s; } }
  function parse(text) {
    let s = String(text || '').trim();
    if (!s) L.fail('Paste a URL or a query string.');
    let url = null;
    // "example.com/page?x=1" or "www.site.pk?x=1" pasted without https:// is still a link
    if (!/^[a-z][a-z0-9+.-]*:\/\//i.test(s) && /^(?:www\.)?[a-z0-9-]+(?:\.[a-z0-9-]+)*\.[a-z]{2,}(?::\d+)?(?:[/?#]|$)/i.test(s)) s = 'https://' + s;
    if (/^[a-z][a-z0-9+.-]*:\/\//i.test(s)) {
      try { url = new URL(s); } catch (e) { L.fail('This URL could not be read.'); }
    }
    if (!url && !/[?=&]/.test(s)) L.fail('No query string found: paste a link with ?name=value parts, or the part after the ? itself.');
    const query = url ? url.search.slice(1) : s.replace(/^[^?]*\?/, '').replace(/#.*$/, '');
    const params = query ? query.split('&').filter(Boolean).map(p => { const i = p.indexOf('='); return i < 0 ? [decode(p), ''] : [decode(p.slice(0, i)), decode(p.slice(i + 1))]; }) : [];
    return { url, params };
  }
  function clean(url, params, sort) {
    const keep = params.filter(([k]) => !TRACKERS.test(k));
    if (sort) keep.sort((a, b) => (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0));
    const q = keep.map(([k, v]) => encodeURIComponent(k) + (v === '' ? '' : '=' + encodeURIComponent(v))).join('&');
    return url.origin + url.pathname + (q ? '?' + q : '') + url.hash;
  }
  const spec = {
    inputs: [
      { id: 'url', label: 'URL or query string', type: 'textarea', value: 'https://shop.example.com/search?q=winter+jacket&size=M&size=L&utm_source=newsletter#results' },
      { id: 'strip', label: 'Make a clean link without tracking parameters', type: 'checkbox', value: true },
      { id: 'sort', label: 'Sort parameters A-Z in the clean link', type: 'checkbox', value: false }
    ],
    compute(v) {
      const { url, params } = parse(v.url);
      if (params.length > 10000) L.fail('That has too many parameters to show (over 10,000).');
      const items = [];
      if (url) {
        items.push({ label: 'Protocol', value: url.protocol.replace(':', '') }, { label: 'Host', value: url.hostname });
        if (url.port) items.push({ label: 'Port', value: url.port });
        items.push({ label: 'Path', value: decodePath(url.pathname) });
        if (url.hash) items.push({ label: 'Fragment', value: decodePath(url.hash.slice(1)) });
      }
      items.push({ label: 'Parameters', value: String(params.length) });
      const counts = {};
      params.forEach(([k]) => { counts[k] = (counts[k] || 0) + 1; });
      const trackers = params.filter(([k]) => TRACKERS.test(k)).map(([k]) => k);
      const out = { items, table: { columns: ['Name', 'Value', 'Note'], rows: params.map(([k, val]) => [k, val, TRACKERS.test(k) ? 'tracking' : counts[k] > 1 ? 'repeated' : '']) } };
      if (trackers.length) items.push({ label: 'Tracking parameters', value: [...new Set(trackers)].join(', ') });
      if (url && v.strip !== false && (trackers.length || v.sort)) { out.text = clean(url, params, v.sort); out.note = trackers.length ? 'Link without tracking parameters shown below.' : 'Link with sorted parameters shown below.'; }
      return out;
    }
  };
  return { meta, spec, parse, clean };
});
