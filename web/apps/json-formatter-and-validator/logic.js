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

  /** Describe the parsed value: top-level kind, how many values, nesting depth. */
  function summary(data) {
    let values = 0;
    const depth = x => {
      values++;
      if (x && typeof x === 'object') {
        const kids = Array.isArray(x) ? x : Object.values(x);
        return 1 + kids.reduce((m, k) => Math.max(m, depth(k)), 0);
      }
      return 0;
    };
    const d = depth(data);
    const top = Array.isArray(data) ? `array of ${data.length} item${data.length === 1 ? '' : 's'}`
      : data && typeof data === 'object' ? `object with ${Object.keys(data).length} key${Object.keys(data).length === 1 ? '' : 's'}` : (data === null ? 'null' : typeof data);
    return { top, values, depth: d };
  }

  /** First number literal (outside strings) too long to survive JSON.parse exactly. */
  function bigNumbers(text) {
    const s = String(text);
    let inStr = false;
    for (let i = 0; i < s.length; i++) {
      const c = s[i];
      if (inStr) { if (c === '\\') i++; else if (c === '"') inStr = false; continue; }
      if (c === '"') { inStr = true; continue; }
      const m = /^-?\d+(\.\d+)?([eE][+-]?\d+)?/.exec(s.slice(i, i + 400));
      if (m && /[\d]/.test(c)) {
        if (m[0].replace(/^-|\.|[eE].*$/g, '').replace(/^0+/, '').length > 15) return m[0];
        i += m[0].length - 1;
      }
    }
    return '';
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
      if (!['2', '4', 'tab', 'min'].includes(String(v.indent))) L.fail('Choose an output style.');
      const out = format(v.json, v.indent, v.sort);
      const s = summary(JSON.parse(out));
      const big = bigNumbers(v.json);
      return {
        items: [{ label: 'Status', value: 'Valid JSON' }, { label: 'Top level', value: s.top }, { label: 'Values inside', value: String(s.values) }, { label: 'Deepest nesting', value: String(s.depth) }],
        text: out, filename: 'formatted.json', mime: 'application/json',
        note: `${out.length.toLocaleString('en-US')} characters` + (big ? ` · Warning: ${big} has more than 15 digits and cannot be stored exactly as a JSON number; quote it as a string to keep every digit.` : '')
      };
    }
  };
  return { meta, spec, format, sortKeys, summary, bigNumbers };
});
