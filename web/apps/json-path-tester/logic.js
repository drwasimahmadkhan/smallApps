(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'json-path-tester', name: 'JSON Path Tester', tagline: 'Query JSON with simple path expressions',
    features: ['JSONPath as in RFC 9535: $.a.b, [0], [-1], [*], ..name, slices [0:2], unions [0,2]', 'Filters: [?@.price < 10], [?@.isbn], with && || ! and brackets',
      'Each match with its exact path, like $[\'store\'][\'book\'][0]', 'Clear messages that point at the mistake in the path'] };

  const MAX_NODES = 10000;
  const isObj = v => v !== null && typeof v === 'object' && !Array.isArray(v);

  // ---------- path parser ----------
  function parser(src, start) {
    let i = start;
    const err = msg => L.fail(`Path problem at character ${i + 1}: ${msg}`);
    const ws = () => { while (i < src.length && /\s/.test(src[i])) i++; };
    function str() {
      const q = src[i++]; let out = '';
      while (i < src.length && src[i] !== q) {
        if (src[i] === '\\') {
          const c = src[i + 1];
          const map = { b: '\b', f: '\f', n: '\n', r: '\r', t: '\t', '/': '/', '\\': '\\', "'": "'", '"': '"' };
          if (c === 'u') { const h = src.slice(i + 2, i + 6); if (!/^[0-9a-fA-F]{4}$/.test(h)) err('bad \\u escape.'); out += String.fromCharCode(parseInt(h, 16)); i += 6; continue; }
          if (!(c in map)) err(`unknown escape \\${c || ''}.`);
          out += map[c]; i += 2; continue;
        }
        out += src[i++];
      }
      if (src[i] !== q) err('a quoted name is not closed.');
      i++;
      return out;
    }
    function int() {
      const m = /^-?\d+/.exec(src.slice(i));
      if (!m) return null;
      i += m[0].length;
      const n = Number(m[0]);
      if (!Number.isSafeInteger(n)) err('that number is too big for an index.');
      return n;
    }
    function selector() {
      ws();
      const c = src[i];
      if (c === '*') { i++; return { t: 'wild' }; }
      if (c === "'" || c === '"') return { t: 'name', name: str() };
      if (c === '?') { i++; ws(); return { t: 'filter', expr: orExpr() }; }
      if (c === ':' || c === '-' || /\d/.test(c || '')) {
        const a = int();
        ws();
        if (src[i] !== ':') { if (a === null) err('expected a number.'); return { t: 'index', i: a }; }
        i++; ws();
        const b = int(); ws();
        let step = null;
        if (src[i] === ':') { i++; ws(); step = int(); }
        return { t: 'slice', start: a, end: b, step: step === null ? 1 : step };
      }
      return err(`unexpected "${c || 'end of path'}" inside [ ].`);
    }
    function bracket() {
      i++; // [
      const sels = [selector()];
      ws();
      while (src[i] === ',') { i++; sels.push(selector()); ws(); }
      if (src[i] !== ']') err(`expected ] or , but found "${src[i] || 'end of path'}".`);
      i++;
      return sels;
    }
    function nameShort() {
      const m = /^[\p{L}_$][\p{L}\p{N}_$-]*/u.exec(src.slice(i));
      if (!m) err('expected a name after the dot (use [\'name\'] for names with spaces or symbols).');
      i += m[0].length;
      return m[0];
    }
    function segments() {
      const segs = [];
      for (;;) {
        ws();
        if (src.startsWith('..', i)) {
          i += 2;
          if (src[i] === '*') { i++; segs.push({ desc: true, sels: [{ t: 'wild' }] }); }
          else if (src[i] === '[') segs.push({ desc: true, sels: bracket() });
          else segs.push({ desc: true, sels: [{ t: 'name', name: nameShort() }] });
        } else if (src[i] === '.') {
          i++;
          if (src[i] === '*') { i++; segs.push({ desc: false, sels: [{ t: 'wild' }] }); }
          else segs.push({ desc: false, sels: [{ t: 'name', name: nameShort() }] });
        } else if (src[i] === '[') segs.push({ desc: false, sels: bracket() });
        else return segs;
      }
    }
    // ---------- filter expressions ----------
    function orExpr() { let l = andExpr(); ws(); while (src.startsWith('||', i)) { i += 2; l = { op: '||', l, r: andExpr() }; ws(); } return l; }
    function andExpr() { let l = unary(); ws(); while (src.startsWith('&&', i)) { i += 2; l = { op: '&&', l, r: unary() }; ws(); } return l; }
    function unary() {
      ws();
      if (src[i] === '!' && src[i + 1] !== '=') { i++; return { op: '!', e: unary() }; }
      if (src[i] === '(') { i++; const e = orExpr(); ws(); if (src[i] !== ')') err('a ( is not closed.'); i++; return e; }
      const left = operand();
      ws();
      const m = /^(==|!=|<=|>=|<|>)/.exec(src.slice(i));
      if (!m) { if (left.kind !== 'path') err('a value on its own is not a test; compare it, like @.price < 10.'); return { op: 'exists', e: left }; }
      i += m[0].length;
      const right = operand();
      return { op: m[0], l: left, r: right };
    }
    function operand() {
      ws();
      const c = src[i];
      if (c === '@' || c === '$') { i++; return { kind: 'path', root: c, segs: segments() }; }
      if (c === "'" || c === '"') return { kind: 'lit', v: str() };
      const num = /^-?(0|[1-9]\d*)(\.\d+)?([eE][-+]?\d+)?/.exec(src.slice(i));
      if (num) { i += num[0].length; return { kind: 'lit', v: Number(num[0]) }; }
      for (const [w, v] of [['true', true], ['false', false], ['null', null]]) if (src.startsWith(w, i) && !/[\w]/.test(src[i + w.length] || '')) { i += w.length; return { kind: 'lit', v }; }
      return err(`expected @, $, a number, a 'string', true, false or null but found "${c || 'end of path'}".`);
    }
    return { segments, pos: () => i };
  }

  function parsePath(path) {
    const src = String(path || '').trim();
    if (!src) L.fail('Type a path that starts with $, like $.store.book[0].title');
    if (src.length > 2000) L.fail('The path is too long.');
    if (src[0] !== '$') L.fail('A path must start with $ (the whole document), like $.items[0].');
    const p = parser(src, 1);
    const segs = p.segments();
    if (p.pos() < src.length) L.fail(`Path problem at character ${p.pos() + 1}: unexpected "${src[p.pos()]}".`);
    return segs;
  }

  // ---------- evaluation ----------
  function children(node) {
    const v = node.value;
    if (Array.isArray(v)) return v.map((x, k) => ({ value: x, path: node.path.concat(k) }));
    if (isObj(v)) return Object.keys(v).map(k => ({ value: v[k], path: node.path.concat(k) }));
    return [];
  }
  function descendants(node, out) {
    out.push(node);
    if (out.length > MAX_NODES * 10) L.fail('The document is too large to search with .. here.');
    for (const c of children(node)) descendants(c, out);
    return out;
  }
  function sliceIdx(len, s) {
    if (s.step === 0) return [];
    const norm = (x, d) => x === null ? d : x < 0 ? x + len : x;
    const out = [];
    if (s.step > 0) {
      const a = Math.min(Math.max(norm(s.start, 0), 0), len), b = Math.min(Math.max(norm(s.end, len), 0), len);
      for (let k = a; k < b; k += s.step) out.push(k);
    } else {
      const a = Math.min(Math.max(norm(s.start, len - 1), -1), len - 1), b = Math.min(Math.max(norm(s.end, -len - 1), -1), len - 1);
      for (let k = a; k > b; k += s.step) out.push(k);
    }
    return out;
  }
  function applySel(sel, node, rootNode, out) {
    const v = node.value;
    if (sel.t === 'name') { if (isObj(v) && Object.prototype.hasOwnProperty.call(v, sel.name)) out.push({ value: v[sel.name], path: node.path.concat(sel.name) }); }
    else if (sel.t === 'wild') out.push(...children(node));
    else if (sel.t === 'index') { if (Array.isArray(v)) { const k = sel.i < 0 ? sel.i + v.length : sel.i; if (k >= 0 && k < v.length) out.push({ value: v[k], path: node.path.concat(k) }); } }
    else if (sel.t === 'slice') { if (Array.isArray(v)) sliceIdx(v.length, sel).forEach(k => out.push({ value: v[k], path: node.path.concat(k) })); }
    else if (sel.t === 'filter') { for (const c of children(node)) if (test(sel.expr, c, rootNode)) out.push(c); }
    if (out.length > MAX_NODES) L.fail(`More than ${MAX_NODES.toLocaleString('en-US')} matches; narrow the path.`);
  }
  function run(segs, start, rootNode) {
    let nodes = [start];
    for (const seg of segs) {
      const next = [];
      for (const n of nodes) for (const m of seg.desc ? descendants(n, []) : [n]) for (const s of seg.sels) applySel(s, m, rootNode, next);
      nodes = next;
    }
    return nodes;
  }
  const NOTHING = Symbol('nothing');
  function value(op, cur, rootNode) {
    if (op.kind === 'lit') return op.v;
    const nodes = run(op.segs, op.root === '@' ? cur : rootNode, rootNode);
    return nodes.length === 1 ? nodes[0].value : NOTHING;
  }
  function deepEq(a, b) {
    if (a === b) return true;
    if (Array.isArray(a) && Array.isArray(b)) return a.length === b.length && a.every((x, k) => deepEq(x, b[k]));
    if (isObj(a) && isObj(b)) { const ka = Object.keys(a), kb = Object.keys(b); return ka.length === kb.length && ka.every(k => Object.prototype.hasOwnProperty.call(b, k) && deepEq(a[k], b[k])); }
    return false;
  }
  const less = (a, b) => (typeof a === 'number' && typeof b === 'number') || (typeof a === 'string' && typeof b === 'string') ? a < b : false;
  function test(e, cur, rootNode) {
    switch (e.op) {
      case '||': return test(e.l, cur, rootNode) || test(e.r, cur, rootNode);
      case '&&': return test(e.l, cur, rootNode) && test(e.r, cur, rootNode);
      case '!': return !test(e.e, cur, rootNode);
      case 'exists': return run(e.e.segs, e.e.root === '@' ? cur : rootNode, rootNode).length > 0;
      default: {
        const a = value(e.l, cur, rootNode), b = value(e.r, cur, rootNode);
        const eq = a === NOTHING || b === NOTHING ? a === b : deepEq(a, b);
        if (e.op === '==') return eq;
        if (e.op === '!=') return !eq;
        if (a === NOTHING || b === NOTHING) return false;
        if (e.op === '<') return less(a, b);
        if (e.op === '>') return less(b, a);
        if (e.op === '<=') return less(a, b) || eq;
        return less(b, a) || eq;
      }
    }
  }

  /** RFC 9535 normalized path, like $['store']['book'][0]. */
  function normalized(path) {
    return '$' + path.map(k => typeof k === 'number' ? `[${k}]` : `['${k.replace(/\\/g, '\\\\').replace(/'/g, "\\'").replace(/[\u0000-\u001f]/g, c => '\\u' + c.charCodeAt(0).toString(16).padStart(4, '0'))}']`).join('');
  }

  function query(json, path) {
    if (!String(json || '').trim()) L.fail('Paste some JSON to search.');
    let doc;
    try { doc = JSON.parse(json); } catch (e) { L.fail('This is not valid JSON: ' + e.message); }
    const segs = parsePath(path);
    const rootNode = { value: doc, path: [] };
    return run(segs, rootNode, rootNode).map(n => ({ path: normalized(n.path), value: n.value }));
  }

  const kind = v => v === null ? 'null' : Array.isArray(v) ? `array (${v.length} items)` : typeof v === 'object' ? `object (${Object.keys(v).length} keys)` : typeof v;
  const short = v => { const s = JSON.stringify(v); return s.length > 200 ? s.slice(0, 197) + '...' : s; };

  const BOOKSTORE = JSON.stringify({ store: { book: [
    { category: 'reference', author: 'Nigel Rees', title: 'Sayings of the Century', price: 8.95 },
    { category: 'fiction', author: 'Evelyn Waugh', title: 'Sword of Honour', price: 12.99 },
    { category: 'fiction', author: 'Herman Melville', title: 'Moby Dick', isbn: '0-553-21311-3', price: 8.99 },
    { category: 'fiction', author: 'J. R. R. Tolkien', title: 'The Lord of the Rings', isbn: '0-395-19395-8', price: 22.99 }],
  bicycle: { color: 'red', price: 399 } } }, null, 2);

  const spec = {
    inputs: [
      { id: 'json', label: 'JSON', type: 'textarea', rows: 12, value: BOOKSTORE, wide: true },
      { id: 'path', label: 'Path', type: 'text', value: '$.store.book[?@.price < 10].title', wide: true, placeholder: "$.store.book[*].author, $..price, $.items[?@.qty > 2]" },
      { id: 'show', label: 'Copy text shows', type: 'select', value: 'values', options: [{ value: 'values', label: 'Matched values as a JSON array' }, { value: 'paths', label: 'Paths of the matches' }, { value: 'both', label: 'Path = value lines' }] }
    ],
    compute(v) {
      if (!['values', 'paths', 'both'].includes(v.show)) L.fail('Choose what the text should show.');
      const res = query(v.json, v.path);
      const text = v.show === 'paths' ? res.map(r => r.path).join('\n') : v.show === 'both' ? res.map(r => r.path + ' = ' + JSON.stringify(r.value)).join('\n') : JSON.stringify(res.map(r => r.value), null, 2);
      return {
        items: [{ label: 'Matches', value: String(res.length) }, { label: 'First match', value: res.length ? short(res[0].value) : 'nothing matched' },
          { label: 'First match type', value: res.length ? kind(res[0].value) : '—' }, { label: 'First match path', value: res.length ? res[0].path : '—' }],
        text, filename: 'matches.json',
        table: { columns: ['Path', 'Value'], rows: res.map(r => [r.path, short(r.value)]) },
        note: 'Supported: $ . .. * [n] [-n] [start:end:step] [a,b] [\'name\'] and filters [?@.x < 1 && @.y] with == != < <= > >= && || ! ( ). Filter functions such as length() and match() are not supported.'
      };
    }
  };
  return { meta, spec, query, parsePath, normalized, BOOKSTORE };
});
