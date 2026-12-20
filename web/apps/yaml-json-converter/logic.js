(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'yaml-json-converter', name: 'YAML ↔ JSON Converter', tagline: 'Convert between YAML and JSON both ways',
    features: ['YAML to JSON and JSON to YAML, or detect which one you pasted', 'Nested maps and lists, flow style [a, b] and {a: 1}, comments', 'Block text (| and >), quoted strings and escapes', 'Anchors, aliases and << merge keys (docker-compose, CI files)', 'Several --- documents become a JSON array; big numbers kept exactly', 'Errors point to the line'] };

  /** An integer too big for a JS number, kept as its exact digits. */
  function Big(text) { this.text = text; }
  const own = (o, k, v) => Object.defineProperty(o, k, { value: v, enumerable: true, writable: true, configurable: true });

  // ---------- scalars ----------
  function resolvePlain(s, line) {
    if (s === '' || s === '~' || /^(null|Null|NULL)$/.test(s)) return null;
    if (/^(true|True|TRUE)$/.test(s)) return true;
    if (/^(false|False|FALSE)$/.test(s)) return false;
    if (/^[-+]?[0-9]+$/.test(s)) { const n = Number(s); return Number.isSafeInteger(n) ? n : new Big(s.replace(/^\+/, '').replace(/^(-?)0+(?=\d)/, '$1')); }
    if (/^0o[0-7]+$/.test(s)) { const n = parseInt(s.slice(2), 8); if (!Number.isSafeInteger(n)) L.fail(`Line ${line}: ${s} is too big.`); return n; }
    if (/^0x[0-9a-fA-F]+$/.test(s)) { const n = parseInt(s.slice(2), 16); if (!Number.isSafeInteger(n)) L.fail(`Line ${line}: ${s} is too big.`); return n; }
    if (/^[-+]?(\.[0-9]+|[0-9]+(\.[0-9]*)?)([eE][-+]?[0-9]+)?$/.test(s)) {
      const n = Number(s);
      if (!Number.isFinite(n)) L.fail(`Line ${line}: ${s} is too large for JSON.`);
      return n;
    }
    if (/^[-+]?\.(inf|Inf|INF)$|^\.(nan|NaN|NAN)$/.test(s)) L.fail(`Line ${line}: ${s} (infinity / not-a-number) cannot be written in JSON.`);
    return s;
  }
  const ESC = { '0': '\0', a: '\x07', b: '\b', t: '\t', '\t': '\t', n: '\n', v: '\v', f: '\f', r: '\r', e: '\x1b', ' ': ' ', '"': '"', '/': '/', '\\': '\\', N: '\x85', _: '\xa0', L: '\u2028', P: '\u2029' };
  /** Body of a double-quoted scalar (between the quotes) → text. */
  function unDouble(body, line) {
    let out = '';
    const parts = body.split('\n');
    for (let p = 0; p < parts.length; p++) {
      let seg = p === 0 ? parts[p] : parts[p].replace(/^[ \t]+/, '');
      const last = p === parts.length - 1;
      if (!last) seg = seg.replace(/[ \t]+$/, m => (/\\$/.test(seg.slice(0, -m.length)) ? m : ''));
      for (let i = 0; i < seg.length; i++) {
        const c = seg[i];
        if (c !== '\\') { out += c; continue; }
        const d = seg[++i];
        if (d === undefined) { out += '\u0001'; break; }            // escaped line break: join without space
        if (d in ESC) { out += ESC[d]; continue; }
        const len = d === 'x' ? 2 : d === 'u' ? 4 : d === 'U' ? 8 : 0;
        const hex = seg.slice(i + 1, i + 1 + len);
        if (!len || !new RegExp('^[0-9a-fA-F]{' + len + '}$').test(hex)) L.fail(`Line ${line}: "\\${d}" is not a valid escape in a double-quoted string.`);
        const cp = parseInt(hex, 16);
        if (cp > 0x10ffff) L.fail(`Line ${line}: \\${d}${hex} is not a valid character.`);
        out += String.fromCodePoint(cp); i += len;
      }
      if (!last) out += '\n';
    }
    return foldQuoted(out);
  }
  /** Line folding inside quoted scalars: one break = space, n breaks = n-1 newlines. */
  function foldQuoted(s) {
    return s.replace(/\u0001\n/g, '').replace(/\n(\n*)/g, (m, extra) => extra.length ? extra : ' ');
  }
  function unSingle(body) {
    const lines = body.split('\n').map((l, i, a) => { let x = i ? l.replace(/^[ \t]+/, '') : l; if (i < a.length - 1) x = x.replace(/[ \t]+$/, ''); return x; });
    return foldQuoted(lines.join('\n')).replace(/''/g, "'");
  }

  /** Remove a trailing " # comment" that is not inside quotes. */
  function stripComment(s) {
    let q = null;
    for (let i = 0; i < s.length; i++) {
      const c = s[i];
      if (q === '"') { if (c === '\\') i++; else if (c === '"') q = null; continue; }
      if (q === "'") { if (c === "'") { if (s[i + 1] === "'") i++; else q = null; } continue; }
      if ((c === '"' || c === "'") && (i === 0 || /[\s[{,]/.test(s[i - 1]))) { q = c; continue; }
      if (c === '#' && (i === 0 || /\s/.test(s[i - 1]))) return s.slice(0, i).replace(/\s+$/, '');
    }
    return s.replace(/\s+$/, '');
  }

  // ---------- flow style: [a, b] {a: 1} ----------
  function parseFlow(text, line, anchors) {
    let i = 0;
    const s = text;
    const err = msg => L.fail(`Line ${line + s.slice(0, i).split('\n').length - 1}: ${msg}`);
    function ws() { for (;;) { while (i < s.length && /\s/.test(s[i])) i++; if (s[i] === '#' && (i === 0 || /\s/.test(s[i - 1]))) { while (i < s.length && s[i] !== '\n') i++; continue; } break; } }
    function quoted() {
      const q = s[i], st = i + 1; let j = st;
      for (;;) {
        if (j >= s.length) err('a quoted string is never closed.');
        if (q === '"' && s[j] === '\\') { j += 2; continue; }
        if (s[j] === q) { if (q === "'" && s[j + 1] === "'") { j += 2; continue; } break; }
        j++;
      }
      i = j + 1;
      return q === '"' ? unDouble(s.slice(st, j), line) : unSingle(s.slice(st, j));
    }
    function plain() {
      const st = i;
      while (i < s.length && !/[,[\]{}]/.test(s[i]) && !(s[i] === ':' && (i + 1 >= s.length || /[\s,[\]{}]/.test(s[i + 1]))) && !(s[i] === '#' && /\s/.test(s[i - 1] || ''))) i++;
      return s.slice(st, i).replace(/\s+/g, ' ').trim();
    }
    function value() {
      ws();
      let anchor = null;
      if (s[i] === '&') { i++; const st = i; while (i < s.length && !/[\s,[\]{}]/.test(s[i])) i++; anchor = s.slice(st, i); ws(); }
      if (s[i] === '!') err('tags (!…) are not supported.');
      let v;
      if (s[i] === '*') { i++; const st = i; while (i < s.length && !/[\s,[\]{}]/.test(s[i])) i++; const n = s.slice(st, i); if (!(n in anchors)) err(`*${n} refers to an anchor &${n} that was not defined above.`); v = anchors[n]; }
      else if (s[i] === '[') {
        i++; v = [];
        for (;;) {
          ws(); if (s[i] === ']') { i++; break; }
          let item = value(); ws();
          if (s[i] === ':') { i++; const o = {}; own(o, keyText(item), value()); item = o; ws(); }
          v.push(item);
          if (s[i] === ',') { i++; continue; }
          if (s[i] === ']') { i++; break; }
          err(s[i] === undefined ? 'a "[" is never closed with "]".' : `expected "," or "]" but found "${s[i]}".`);
        }
      } else if (s[i] === '{') {
        i++; v = {};
        for (;;) {
          ws(); if (s[i] === '}') { i++; break; }
          const k = keyText(value()); ws();
          let val = null;
          if (s[i] === ':') { i++; ws(); val = (s[i] === ',' || s[i] === '}') ? null : value(); ws(); }
          if (Object.prototype.hasOwnProperty.call(v, k)) err(`the key "${k}" appears twice.`);
          own(v, k, val);
          if (s[i] === ',') { i++; continue; }
          if (s[i] === '}') { i++; break; }
          err(s[i] === undefined ? 'a "{" is never closed with "}".' : `expected "," or "}" but found "${s[i]}".`);
        }
      } else if (s[i] === '"' || s[i] === "'") v = quoted();
      else { const p = plain(); if (p === '' && !/[,\]}]/.test(s[i] || '')) err(`unexpected "${s[i] || 'end'}".`); v = resolvePlain(p, line); }
      if (anchor) anchors[anchor] = v;
      return v;
    }
    const v = value(); ws();
    if (i < s.length) err(`unexpected "${s[i]}" after the end of the [ ] or { } value.`);
    return v;
  }
  function keyText(k) {
    if (k instanceof Big) return k.text;
    if (k !== null && typeof k === 'object') L.fail('Lists or maps used as keys cannot be written in JSON.');
    return String(k);
  }

  // ---------- block style ----------
  function parseDocument(lines, firstLine, anchors) {
    let pos = 0;
    const ln = p => firstLine + p;
    const isBlank = l => /^\s*(#.*)?$/.test(l);
    function indentOf(p) {
      const l = lines[p];
      const m = /^[ \t]*/.exec(l)[0];
      if (m.includes('\t') && l.trim()) L.fail(`Line ${ln(p)}: use spaces, not tabs, to indent YAML.`);
      return m.length;
    }
    function skip() { while (pos < lines.length && isBlank(lines[pos])) pos++; }
    function keyColon(c) {
      if (/^[[{|>&*!%@`]/.test(c) || /^-( |$)/.test(c) || /^\?( |$)/.test(c)) return -1;
      if (c[0] === '"' || c[0] === "'") {
        let j = 1;
        for (;;) {
          if (j >= c.length) return -1;
          if (c[0] === '"' && c[j] === '\\') { j += 2; continue; }
          if (c[j] === c[0]) { if (c[0] === "'" && c[j + 1] === "'") { j += 2; continue; } break; }
          j++;
        }
        let k = j + 1; while (c[k] === ' ') k++;
        return c[k] === ':' && (k + 1 >= c.length || /\s/.test(c[k + 1])) ? k : -1;
      }
      for (let i = 0; i < c.length; i++) {
        if (c[i] === '#' && i > 0 && /\s/.test(c[i - 1])) return -1;
        if (c[i] === ':' && (i + 1 >= c.length || /\s/.test(c[i + 1]))) return i;
      }
      return -1;
    }
    function keyOf(raw, p) {
      const t = raw.trim();
      if (t[0] === '"') return unDouble(t.slice(1, -1), ln(p));
      if (t[0] === "'") return unSingle(t.slice(1, -1));
      return keyText(resolvePlain(t, ln(p)));
    }
    /** Node starting at the next line, if it is indented at least minIndent. */
    function node(minIndent) {
      skip();
      if (pos >= lines.length) return null;
      const ind = indentOf(pos);
      if (ind < minIndent) return null;
      const c = lines[pos].slice(ind);
      if (/^-( |$)/.test(c)) return seq(ind);
      if (/^\?( |$)/.test(c)) L.fail(`Line ${ln(pos)}: complex keys with "?" are not supported.`);
      if (keyColon(c) >= 0) return map(ind);
      const p = pos; pos++;
      return inlineValue(c, minIndent - 1, p);
    }
    function props(rest, p) {
      let anchor = null, r = rest.replace(/^\s+/, '');
      for (;;) {
        let m;
        if ((m = /^&([^\s,[\]{}]+)\s*/.exec(r))) { anchor = m[1]; r = r.slice(m[0].length); continue; }
        if ((m = /^!!str\s+/.exec(r))) { r = r.slice(m[0].length); return { anchor, rest: r, str: true }; }
        if (/^!/.test(r)) L.fail(`Line ${ln(p)}: tags like ${r.split(/\s/)[0]} are not supported (custom tags have no JSON equivalent).`);
        break;
      }
      return { anchor, rest: r };
    }
    function valueAfter(rawRest, ind, p, allowSameIndentSeq) {
      const pr = props(rawRest, p);
      let v;
      if (stripComment(pr.rest) === '') {
        skip();
        if (pos < lines.length && indentOf(pos) > ind) v = node(ind + 1);
        else if (allowSameIndentSeq && pos < lines.length && indentOf(pos) === ind && /^-( |$)/.test(lines[pos].slice(ind))) v = seq(ind);
        else v = null;
      } else v = inlineValue(pr.rest, ind, p, pr.str);
      if (pr.anchor) anchors[pr.anchor] = v;
      return v;
    }
    function map(ind) {
      const obj = {}, merges = [];
      for (;;) {
        skip();
        if (pos >= lines.length) break;
        const i2 = indentOf(pos);
        if (i2 < ind) break;
        const c = lines[pos].slice(i2);
        if (i2 > ind) L.fail(`Line ${ln(pos)}: this line is indented more than the key above it. Check the spaces at the start.`);
        if (/^-( |$)/.test(c)) L.fail(`Line ${ln(pos)}: a list item "-" here mixes with "key: value" lines at the same indent.`);
        if (/^\?( |$)/.test(c)) L.fail(`Line ${ln(pos)}: complex keys with "?" are not supported.`);
        const k = keyColon(c);
        if (k < 0) L.fail(`Line ${ln(pos)}: expected "key: value" here. (A colon must be followed by a space.)`);
        const p = pos, key = keyOf(c.slice(0, k), p);
        pos++;
        const v = valueAfter(c.slice(k + 1), ind, p, true);
        if (key === '<<') { (Array.isArray(v) ? v : [v]).forEach(m => { if (!m || typeof m !== 'object' || Array.isArray(m)) L.fail(`Line ${ln(p)}: "<<" must merge a map (like <<: *defaults).`); merges.push(m); }); continue; }
        if (Object.prototype.hasOwnProperty.call(obj, key)) L.fail(`Line ${ln(p)}: the key "${key}" appears twice in the same map.`);
        own(obj, key, v);
      }
      if (!merges.length) return obj;
      // merged keys come first (earlier merges win), then the map's own keys override them
      const out = {};
      for (const m of merges) for (const k of Object.keys(m)) if (!Object.prototype.hasOwnProperty.call(out, k)) own(out, k, m[k]);
      for (const k of Object.keys(obj)) own(out, k, obj[k]);
      return out;
    }
    function seq(ind) {
      const arr = [];
      for (;;) {
        skip();
        if (pos >= lines.length) break;
        const i2 = indentOf(pos);
        const c = lines[pos].slice(i2);
        if (i2 < ind || !/^-( |$)/.test(c)) { if (i2 === ind && !/^-( |$)/.test(c) && keyColon(c) < 0) L.fail(`Line ${ln(pos)}: expected another "- item" here.`); break; }
        if (i2 > ind) L.fail(`Line ${ln(pos)}: this list item is indented more than the one above it.`);
        const rest = c.slice(1);
        const off = 1 + /^ */.exec(rest)[0].length;
        const body = c.slice(off);
        const p = pos;
        if (/^-( |$)/.test(body) || (keyColon(stripComment(body)) >= 0 && !/^[&!]/.test(body))) {
          lines[pos] = ' '.repeat(ind + off) + body;           // "- key: v" starts a map (or list) at the item's column
          arr.push(node(ind + off));
        } else { pos++; arr.push(valueAfter(rest, ind, p, false)); }
      }
      return arr;
    }
    /** A value written after "key:" or "- " on line p (may continue on following lines). */
    function inlineValue(raw, parentIndent, p, forceStr) {
      const t = raw.replace(/^\s+/, '');
      if (t[0] === '*') {
        const m = /^\*([^\s,[\]{}]+)\s*$/.exec(stripComment(t));
        if (!m) L.fail(`Line ${ln(p)}: an alias is written like *name.`);
        if (!(m[1] in anchors)) L.fail(`Line ${ln(p)}: *${m[1]} refers to an anchor &${m[1]} that was not defined above.`);
        return anchors[m[1]];
      }
      if (t[0] === '|' || t[0] === '>') return blockScalar(stripComment(t), parentIndent, p);
      if (t[0] === '"' || t[0] === "'") {
        const q = t[0];
        let text = t, j = 1, lineCount = 0;
        for (;;) {
          if (j >= text.length) {
            if (pos >= lines.length) L.fail(`Line ${ln(p)}: this quoted string is never closed with ${q}.`);
            text += '\n' + lines[pos]; pos++; lineCount++; continue;
          }
          if (q === '"' && text[j] === '\\') { j += 2; continue; }
          if (text[j] === q) { if (q === "'" && text[j + 1] === "'") { j += 2; continue; } break; }
          j++;
        }
        const after = text.slice(j + 1);
        if (stripComment(' ' + after).trim() !== '') L.fail(`Line ${ln(p) + lineCount}: unexpected text after the closing quote.`);
        return q === '"' ? unDouble(text.slice(1, j), ln(p)) : unSingle(text.slice(1, j));
      }
      if (t[0] === '[' || t[0] === '{') {
        let text = stripComment(t), depth = 0;
        const count = x => { let d = 0, q = null; for (let i = 0; i < x.length; i++) { const c = x[i]; if (q) { if (q === '"' && c === '\\') i++; else if (c === q) q = null; } else if (c === '"' || c === "'") q = c; else if (c === '[' || c === '{') d++; else if (c === ']' || c === '}') d--; } return d; };
        depth = count(text);
        while (depth > 0 && pos < lines.length) { text += '\n' + stripComment(lines[pos]); pos++; depth = count(text); }
        return parseFlow(text, ln(p), anchors);
      }
      // plain scalar, possibly over several lines
      const parts = [stripComment(t)];
      if (/: |:$/.test(parts[0]) && !forceStr) L.fail(`Line ${ln(p)}: a value cannot contain ": " unless it is in quotes.`);
      while (pos < lines.length) {
        const l = lines[pos];
        if (/^\s*$/.test(l)) { let k = pos; while (k < lines.length && /^\s*$/.test(lines[k])) k++; if (k < lines.length && /^\s*[^#\s]/.test(lines[k]) && indentOf(k) > parentIndent) { for (; pos < k; pos++) parts.push(''); continue; } break; }
        if (/^\s*#/.test(l) || indentOf(pos) <= parentIndent) break;
        const c = stripComment(l.trim());
        if (keyColon(c) >= 0 || /^-( |$)/.test(c)) L.fail(`Line ${ln(pos)}: found "${c.slice(0, 30)}" inside the text value that starts on line ${ln(p)}. Check the indentation, and that every "key:" is followed by a space.`);
        parts.push(c); pos++;
      }
      const joined = parts.reduce((acc, x, i) => i === 0 ? x : x === '' ? acc + '\n' : (acc.endsWith('\n') || acc === '' ? acc + x : acc + ' ' + x), '');
      return forceStr ? joined : (parts.length > 1 ? joined : resolvePlain(joined, ln(p)));
    }
    function blockScalar(header, parentIndent, p) {
      const m = /^([|>])([1-9])?([-+])?$|^([|>])([-+])([1-9])$/.exec(header);
      if (!m) L.fail(`Line ${ln(p)}: a block text starts with | or > (optionally |- |+ >- >+), then a new line.`);
      const literal = (m[1] || m[4]) === '|', chomp = m[3] || m[5] || '', explicit = m[2] || m[6];
      let content = explicit ? Math.max(0, parentIndent) + Number(explicit) : -1;
      const body = [];
      while (pos < lines.length) {
        const l = lines[pos];
        if (/^ *$/.test(l)) { body.push(''); pos++; continue; }
        const ind = /^ */.exec(l)[0].length;
        if (content < 0) { if (ind <= parentIndent) break; content = ind; }
        if (ind < content) break;
        body.push(l.slice(content)); pos++;
      }
      let trail = 0; while (body.length && body[body.length - 1] === '') { body.pop(); trail++; }
      let text;
      if (literal) text = body.join('\n');
      else {
        text = '';
        for (let i = 0; i < body.length; i++) {
          const cur = body[i], prev = body[i - 1];
          if (i === 0) { text = cur; continue; }
          const more = x => /^[ \t]/.test(x);
          if (cur === '') { text += '\n'; continue; }
          if (prev === '' || more(cur) || more(prev)) text += (prev === '' && !more(cur) && !(i >= 2 && more(body[i - 2])) ? '' : '\n') + cur;
          else text += ' ' + cur;
        }
      }
      if (!body.length) return chomp === '+' ? '\n'.repeat(trail) : '';
      if (chomp === '-') return text;
      if (chomp === '+') return text + '\n' + '\n'.repeat(trail);
      return text + '\n';
    }
    const v = node(0);
    skip();
    if (pos < lines.length) L.fail(`Line ${ln(pos)}: unexpected text here. Check the indentation.`);
    return v;
  }

  /** YAML text → { value, docs } (several documents become an array). */
  function parseYaml(text) {
    const all = String(text).replace(/^\uFEFF/, '').replace(/\r\n?/g, '\n').split('\n');
    const docs = []; let cur = [], start = 1, started = false;
    const anchors = {};
    all.forEach((l, i) => {
      if (/^%/.test(l) && !started) { start = i + 2; return; }
      const m = /^---(?:\s(.*))?$/.exec(l);
      if (m) {
        if (started || cur.some(x => !/^\s*(#.*)?$/.test(x))) docs.push({ lines: cur, start });
        cur = m[1] && m[1].trim() ? [m[1]] : []; start = i + (m[1] && m[1].trim() ? 1 : 2); started = true; return;
      }
      if (/^\.\.\.\s*$/.test(l)) { docs.push({ lines: cur, start }); cur = []; start = i + 2; started = false; return; }
      cur.push(l);
    });
    if (cur.some(x => !/^\s*(#.*)?$/.test(x)) || !docs.length) docs.push({ lines: cur, start });
    const values = docs.map(d => parseDocument(d.lines, d.start, anchors));
    return { value: values.length === 1 ? values[0] : values, docs: values.length };
  }

  // ---------- output ----------
  function toJson(v, unit, cur) {
    cur = cur || '';
    if (v instanceof Big) return v.text;
    if (v === null || typeof v !== 'object') return JSON.stringify(v);
    const inner = cur + unit;
    if (Array.isArray(v)) return v.length ? '[\n' + v.map(x => inner + toJson(x, unit, inner)).join(',\n') + '\n' + cur + ']' : '[]';
    const keys = Object.keys(v);
    return keys.length ? '{\n' + keys.map(k => inner + JSON.stringify(k) + ': ' + toJson(v[k], unit, inner)).join(',\n') + '\n' + cur + '}' : '{}';
  }

  /** Does this text need quotes to stay a string in YAML (1.2 and the older 1.1 rules)? */
  function needsQuotes(s) {
    return s === '' || s !== s.trim() || /^[-?:,[\]{}#&*!|>'"%@`]/.test(s) || /: |:$| #|\t/.test(s) || /[\x00-\x1f\x7f-\x9f\u2028\u2029\uFEFF]/.test(s) ||
      /^[-+]?\.?\d/.test(s) || /^(~|null|true|false|yes|no|on|off|y|n)$/i.test(s) || /^[-+]?\.(inf|nan)$/i.test(s) || /^0[ox]/i.test(s);
  }
  function yamlStr(s, ind) {
    if (s.includes('\n') && !/[\x00-\x08\x0b-\x1f\x7f\u2028\u2029\uFEFF\r]/.test(s) && s.trim() !== '' && !/^[ \t]/.test(s)) {
      const trail = /\n*$/.exec(s)[0].length;
      const head = trail === 0 ? '|-' : trail === 1 ? '|' : '|+';
      const body = (trail ? s.slice(0, -trail) : s).split('\n').concat(trail > 1 ? Array(trail - 1).fill('') : []);
      return head + '\n' + body.map(l => l ? ind + l : '').join('\n');
    }
    return needsQuotes(s) ? JSON.stringify(s) : s;
  }
  function toYaml(v, unit, cur) {
    cur = cur || '';
    if (v instanceof Big) return v.text;
    if (v === null) return 'null';
    if (typeof v === 'string') return yamlStr(v, cur + unit);
    if (typeof v !== 'object') return String(v);
    const isEmpty = x => x !== null && typeof x === 'object' && !(x instanceof Big) && (Array.isArray(x) ? !x.length : !Object.keys(x).length);
    if (Array.isArray(v)) {
      if (!v.length) return '[]';
      return v.map(x => {
        if (x !== null && typeof x === 'object' && !(x instanceof Big) && !isEmpty(x)) {
          const sub = toYaml(x, unit, cur + ' '.repeat(2));
          return '- ' + sub.replace(new RegExp('^' + (cur + '  ').replace(/[^\n]/g, ' ')), '');
        }
        return '- ' + toYaml(x, unit, cur + '  ');
      }).join('\n' + cur);
    }
    const keys = Object.keys(v);
    if (!keys.length) return '{}';
    return keys.map(k => {
      const key = needsQuotes(k) ? JSON.stringify(k) : k;
      const x = v[k];
      if (x !== null && typeof x === 'object' && !(x instanceof Big) && !isEmpty(x)) return key + ':\n' + cur + unit + toYaml(x, unit, cur + unit);
      return key + ': ' + toYaml(x, unit, cur);
    }).join('\n' + cur);
  }

  /** JSON text → value, keeping integers too big for JavaScript exact. */
  function parseJson(text) {
    const tag = 'BIG' + Math.random().toString(36).slice(2) + '_';
    const bigs = [];
    const safe = String(text).replace(/"(?:[^"\\]|\\.)*"|-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?/g, m => {
      if (m[0] === '"' || /[.eE]/.test(m) || Number.isSafeInteger(Number(m))) return m;
      bigs.push(m); return '"' + tag + (bigs.length - 1) + '"';
    });
    let v;
    try { v = JSON.parse(safe); } catch (e) { L.fail('This is not valid JSON: ' + e.message.replace(/^JSON\.parse: /, '').replace(new RegExp('"' + tag + '\\d+"', 'g'), 'number')); }
    if (!bigs.length) return v;
    const fix = x => {
      if (typeof x === 'string' && x.startsWith(tag)) return new Big(bigs[+x.slice(tag.length)]);
      if (Array.isArray(x)) return x.map(fix);
      if (x && typeof x === 'object') { const o = {}; for (const k of Object.keys(x)) own(o, k, fix(x[k])); return o; }
      return x;
    };
    return fix(v);
  }

  function count(v) {
    let n = 0;
    (function walk(x) { if (x && typeof x === 'object' && !(x instanceof Big)) { n++; (Array.isArray(x) ? x : Object.values(x)).forEach(walk); } })(v);
    return n;
  }

  function convert(text, direction, indent) {
    const src = String(text === undefined ? '' : text);
    if (!src.trim()) L.fail('Paste some YAML or JSON to convert.');
    if (src.length > 5000000) L.fail('The text is too long (over 5,000,000 characters).');
    let dir = direction;
    if (dir === 'auto') {
      const t = src.trim();
      dir = 'yaml2json';
      if (/^[[{"]/.test(t) || /^-?\d/.test(t) && !/\n/.test(t)) { try { parseJson(t); dir = 'json2yaml'; } catch (e) { /* not JSON: treat as YAML */ } }
    }
    const unit = ' '.repeat(indent);
    if (dir === 'json2yaml') {
      const v = parseJson(src);
      return { dir, text: toYaml(v, unit, '') + '\n', docs: 1, nodes: count(v) };
    }
    if (dir !== 'yaml2json') L.fail('Choose which way to convert.');
    const r = parseYaml(src);
    return { dir, text: toJson(r.value, unit, '') + '\n', docs: r.docs, nodes: count(r.value) };
  }

  const spec = {
    inputs: [
      { id: 'text', label: 'YAML or JSON', type: 'textarea', rows: 12, wide: true,
        value: '# docker-compose style example\nx-env: &env\n  TZ: Asia/Karachi\n  DEBUG: "false"\nservices:\n  web:\n    image: nginx:1.27\n    ports:\n      - "8080:80"\n    environment:\n      <<: *env\n      APP_NAME: Rasheed Traders\n  db:\n    image: postgres:16\n    environment: *env\nnotes: |\n  Backups run at 2 am.\n  Ask Sana before changing ports.\n' },
      { id: 'direction', label: 'Convert', type: 'select', value: 'auto', options: [{ value: 'auto', label: 'Detect automatically' }, { value: 'yaml2json', label: 'YAML → JSON' }, { value: 'json2yaml', label: 'JSON → YAML' }] },
      { id: 'indent', label: 'Indent', type: 'select', value: '2', options: [{ value: '2', label: '2 spaces' }, { value: '4', label: '4 spaces' }] }
    ],
    compute(v) {
      const indent = L.num(v.indent, 'Indent', { min: 2, max: 4, integer: true });
      let r;
      try { r = convert(v.text, v.direction, indent); } catch (e) { if (e instanceof RangeError) L.fail('The data is nested too deeply to convert.'); throw e; }
      return {
        items: [{ label: 'Converted', value: r.dir === 'json2yaml' ? 'JSON → YAML' : 'YAML → JSON' }, { label: 'Documents', value: String(r.docs) + (r.docs > 1 ? ' (as a JSON array)' : '') },
          { label: 'Maps and lists', value: String(r.nodes) }, { label: 'Lines', value: String(r.text.trimEnd().split('\n').length) }],
        text: r.text, filename: r.dir === 'json2yaml' ? 'converted.yaml' : 'converted.json',
        note: 'Follows YAML 1.2: yes/no/on/off stay text, and values like 1.10 become numbers unless quoted. When writing YAML, text that older YAML readers could mistake for a number, date or yes/no is quoted. Comments are not carried over.'
      };
    }
  };
  return { meta, spec, parseYaml, parseJson, toJson, toYaml, convert, Big };
});
