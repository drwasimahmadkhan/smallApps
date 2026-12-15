(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'json-formatter-and-validator', name: 'JSON Formatter & Validator', tagline: 'Pretty-print, minify and find errors in JSON',
    features: ['Pretty print with 2 or 4 spaces or tabs', 'Minify', 'Sort keys', 'Exact line and column of syntax errors'] };

  /** Turn a JSON.parse error into a line/column message. */
  function locate(text, err) {
    const m = /position (\d+)/.exec(err.message) || /at (\d+)/.exec(err.message);
    if (!m) return err.message.replace(/^JSON\.parse: /, '');
    const pos = Number(m[1]);
    const before = text.slice(0, pos);
    const line = before.split('\n').length;
    const col = pos - before.lastIndexOf('\n');
    return `Invalid JSON at line ${line}, column ${col}: ${err.message.replace(/ in JSON at position \d+.*$/, '').replace(/^JSON\.parse: /, '')}`;
  }

  function sortKeys(x) {
    if (Array.isArray(x)) return x.map(sortKeys);
    if (x && typeof x === 'object') return Object.keys(x).sort().reduce((o, k) => { o[k] = sortKeys(x[k]); return o; }, {});
    return x;
  }

  function format(text, indent, sort) {
    if (!String(text).trim()) L.fail('Paste some JSON to format.');
    let data;
    try { data = JSON.parse(text); } catch (e) { L.fail(locate(text, e)); }
    if (sort) data = sortKeys(data);
    const ind = indent === 'min' ? undefined : indent === 'tab' ? '\t' : Number(indent);
    return JSON.stringify(data, null, ind);
  }

  const spec = {
    inputs: [
      { id: 'json', label: 'JSON', type: 'textarea', rows: 12, value: '{"name":"smallApps","apps":[1,2,3],"ok":true}' },
      { id: 'indent', label: 'Output', type: 'select', value: '2', options: [{ value: '2', label: '2 spaces' }, { value: '4', label: '4 spaces' }, { value: 'tab', label: 'Tabs' }, { value: 'min', label: 'Minified' }] },
      { id: 'sort', label: 'Sort keys A–Z', type: 'checkbox', value: false }
    ],
    compute(v) {
      const out = format(v.json, v.indent, v.sort);
      return { text: out, filename: 'formatted.json', mime: 'application/json', note: `Valid JSON · ${out.length.toLocaleString('en-US')} characters` };
    }
  };
  return { meta, spec, format, sortKeys };
});
