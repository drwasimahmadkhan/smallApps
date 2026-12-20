(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'json-formatter-and-validator', name: 'JSON Formatter & Validator', tagline: 'Pretty-print, minify and find errors in JSON',
    features: ['Pretty print with 2 or 4 spaces or tabs', 'Minify', 'Sort keys', 'Exact line and column of syntax errors', 'Warns about repeated keys and numbers that would lose digits'] };

  /** Turn a JSON.parse error into a line/column message. */
  function locate(text, err) {
    const m = /position (\d+)/.exec(err.message) || /at (\d+)/.exec(err.message);
    if (!m) return 'Invalid JSON: ' + err.message.replace(/^JSON\.parse: /, '');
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

  /** A number written as 0.digits x 10^exp, so "1.50", "15e-1" and "1.5" compare equal. */
  function normNumber(lit) {
    const neg = lit[0] === '-';
    const [m, e] = lit.replace(/^[-+]/, '').toLowerCase().split('e');
    const [ip, fp = ''] = m.split('.');
    let digits = ip + fp, exp = (e ? Number(e) : 0) + ip.length;
    const lead = digits.length - digits.replace(/^0+/, '').length;
    digits = digits.slice(lead).replace(/0+$/, ''); exp -= lead;
    return digits ? (neg ? '-' : '') + digits + 'e' + exp : '0';
  }

  /**
   * First number literal (outside strings) that JSON.parse cannot keep exactly: too many digits,
   * too big (becomes Infinity, written as null) or too small (becomes 0). Returns { literal, becomes } or null.
   */
  function bigNumbers(text) {
    const s = String(text), num = /-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?/y;
    for (let i = 0; i < s.length; i++) {
      const c = s[i];
      if (c === '"') { i++; while (i < s.length && s[i] !== '"') { if (s[i] === '\\') i++; i++; } continue; }
      if (c !== '-' && (c < '0' || c > '9')) continue;
      num.lastIndex = i;
      const m = num.exec(s);
      if (!m) continue;
      const n = Number(m[0]), back = JSON.stringify(n);
      if (!Number.isFinite(n) || normNumber(m[0]) !== normNumber(String(n))) return { literal: m[0], becomes: back };
      i += m[0].length - 1;
    }
    return null;
  }

  /** First key that appears twice in the same object (JSON.parse silently keeps only the last). Text must already be valid JSON. */
  function duplicateKey(text) {
    const s = String(text), stack = [];
    for (let i = 0; i < s.length; i++) {
      const c = s[i], top = stack[stack.length - 1];
      if (c === '{') stack.push({ obj: true, keys: new Set(), wantKey: true });
      else if (c === '[') stack.push({ obj: false });
      else if (c === '}' || c === ']') stack.pop();
      else if (c === ',' && top && top.obj) top.wantKey = true;
      else if (c === '"') {
        const from = i;
        i++;
        while (i < s.length && s[i] !== '"') { if (s[i] === '\\') i++; i++; }
        if (top && top.obj && top.wantKey) {
          const key = JSON.parse(s.slice(from, i + 1));
          if (top.keys.has(key)) return key;
          top.keys.add(key); top.wantKey = false;
        }
      }
    }
    return null;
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
      const big = bigNumbers(v.json), dup = duplicateKey(v.json);
      return {
        items: [{ label: 'Status', value: 'Valid JSON' }, { label: 'Top level', value: s.top }, { label: 'Values inside', value: String(s.values) }, { label: 'Deepest nesting', value: String(s.depth) }],
        text: out, filename: 'formatted.json', mime: 'application/json',
        note: `${out.length.toLocaleString('en-US')} characters` +
          (dup !== null ? ` · Warning: the key "${dup}" appears twice in one object. JSON keeps only the last value, so the earlier one is not in the output.` : '') +
          (big ? ` · Warning: the number ${big.literal} cannot be stored exactly and becomes ${big.becomes} in the output; quote it as a string to keep every digit.` : '')
      };
    }
  };
  return { meta, spec, format, sortKeys, summary, bigNumbers, duplicateKey };
});
