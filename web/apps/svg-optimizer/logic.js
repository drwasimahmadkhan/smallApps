(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'svg-optimizer', name: 'SVG Optimizer', tagline: 'Remove metadata and whitespace from SVG files',
    features: ['Removes comments, the XML declaration, editor metadata (Inkscape, Sodipodi, Illustrator, Sketch, Figma ids) and unused namespace declarations',
      'Removes whitespace between tags but keeps the spaces inside <text>, <style> and anything marked xml:space="preserve"', 'Shortens path data (M10 10L20 20) and can round coordinates to the decimals you choose',
      'Keeps <title> and <desc> for screen readers unless you choose to drop them', 'Shows the size before and after, what was removed, and gives the optimised file to download',
      'Checks that tags are properly closed and refuses broken files instead of guessing']
  };

  const MAX = 2 * 1024 * 1024;
  const EDITOR_PREFIXES = ['inkscape', 'sodipodi', 'sketch', 'serif', 'figma', 'i', 'x', 'graph', 'a', 'dc', 'cc', 'rdf'];
  const KEEP_SPACE = new Set(['text', 'tspan', 'textPath', 'title', 'desc', 'style', 'script', 'foreignObject']);

  /** Parses SVG/XML text into a tree of { type, name, attrs, children } nodes. Refuses broken nesting. */
  function parse(src) {
    const rootNode = { type: 'root', children: [] };
    const stack = [rootNode];
    let i = 0;
    const lineAt = p => src.slice(0, p).split('\n').length;
    const top = () => stack[stack.length - 1];
    while (i < src.length) {
      if (src.startsWith('<!--', i)) {
        const e = src.indexOf('-->', i + 4);
        if (e < 0) L.fail(`A comment that starts on line ${lineAt(i)} is never closed with -->.`);
        top().children.push({ type: 'comment', raw: src.slice(i, e + 3) }); i = e + 3; continue;
      }
      if (src.startsWith('<![CDATA[', i)) {
        const e = src.indexOf(']]>', i);
        if (e < 0) L.fail(`A CDATA section on line ${lineAt(i)} is never closed with ]]>.`);
        top().children.push({ type: 'cdata', raw: src.slice(i, e + 3) }); i = e + 3; continue;
      }
      if (src.startsWith('<?', i)) {
        const e = src.indexOf('?>', i);
        if (e < 0) L.fail(`The <? instruction on line ${lineAt(i)} is never closed with ?>.`);
        top().children.push({ type: 'pi', raw: src.slice(i, e + 2) }); i = e + 2; continue;
      }
      if (src.startsWith('<!', i)) {
        // DOCTYPE, possibly with an internal subset in [ ].
        let j = i + 2, depth = 0;
        while (j < src.length && !(src[j] === '>' && depth === 0)) { if (src[j] === '[') depth++; else if (src[j] === ']') depth--; j++; }
        if (j >= src.length) L.fail(`The <! declaration on line ${lineAt(i)} is never closed.`);
        top().children.push({ type: 'doctype', raw: src.slice(i, j + 1) }); i = j + 1; continue;
      }
      if (src[i] === '<' && src[i + 1] === '/') {
        const m = /^<\/([A-Za-z_][\w.:-]*)\s*>/.exec(src.slice(i, i + 300));
        if (!m) L.fail(`A closing tag on line ${lineAt(i)} is broken.`);
        const open = top();
        if (open.type !== 'element') L.fail(`</${m[1]}> on line ${lineAt(i)} closes a tag that was never opened.`);
        if (open.name !== m[1]) L.fail(`</${m[1]}> on line ${lineAt(i)} does not match the open <${open.name}>.`);
        stack.pop(); i += m[0].length; continue;
      }
      if (src[i] === '<') {
        const nm = /^<([A-Za-z_][\w.:-]*)/.exec(src.slice(i, i + 300));
        if (!nm) L.fail(`There is a stray "<" on line ${lineAt(i)}. Write it as &lt; in text.`);
        let j = i + nm[0].length;
        const attrs = [];
        for (;;) {
          const ws = /^\s*/.exec(src.slice(j, j + 1000))[0]; j += ws.length;
          if (src.startsWith('/>', j)) { j += 2; top().children.push({ type: 'element', name: nm[1], attrs, children: [] }); break; }
          if (src[j] === '>') {
            j += 1;
            const el = { type: 'element', name: nm[1], attrs, children: [] };
            top().children.push(el); stack.push(el); break;
          }
          if (j >= src.length) L.fail(`The <${nm[1]}> tag on line ${lineAt(i)} is never closed with >.`);
          const am = /^([A-Za-z_][\w.:-]*)\s*=\s*(?:"([^"]*)"|'([^']*)')/.exec(src.slice(j, j + MAX));
          if (!am || !ws && attrs.length) L.fail(`An attribute of <${nm[1]}> on line ${lineAt(j)} is broken (each needs name="value").`);
          if (attrs.some(a => a.name === am[1])) L.fail(`<${nm[1]}> on line ${lineAt(j)} has the attribute ${am[1]} twice.`);
          attrs.push({ name: am[1], value: am[2] !== undefined ? am[2] : am[3] });
          j += am[0].length;
        }
        i = j; continue;
      }
      const e = src.indexOf('<', i);
      const end = e < 0 ? src.length : e;
      top().children.push({ type: 'text', raw: src.slice(i, end) }); i = end;
    }
    if (stack.length > 1) L.fail(`The <${top().name}> tag is never closed.`);
    const roots = rootNode.children.filter(c => c.type === 'element');
    if (roots.length !== 1 || roots[0].name.replace(/^.*:/, '') !== 'svg') L.fail('This is not an SVG file: it needs exactly one <svg> element around everything.');
    if (rootNode.children.some(c => c.type === 'text' && c.raw.trim())) L.fail('There is text outside the <svg> element.');
    return rootNode;
  }

  // ---- Numbers and path data ----
  function fmtNum(n, decimals) {
    let x = decimals === null ? n : L.round(n, decimals);
    if (Object.is(x, -0) || Math.abs(x) < 1e-12) x = 0;
    let s = String(x);
    if (/e/.test(s)) return s;
    s = s.replace(/^(-?)0\./, '$1.');
    return s;
  }
  const NUM = /^[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?/;
  const ARGS = { m: 2, l: 2, h: 1, v: 1, c: 6, s: 4, q: 4, t: 2, a: 7, z: 0 };

  /** Shortest equivalent path data; decimals = null keeps every digit. Refuses path data it cannot read. */
  function minifyPath(d, decimals) {
    const s = String(d);
    let i = 0, out = '', prevCmd = '', prevNum = null;
    const skip = () => { while (i < s.length && /[\s,]/.test(s[i])) i++; };
    const emit = str => {
      if (prevNum !== null && !/^[-.]/.test(str) && /[\d.]$/.test(out)) out += ' ';
      else if (prevNum !== null && str[0] === '.' && !/[.eE]/.test(prevNum.replace(/^-/, '')) && /\d$/.test(out)) out += ' ';
      out += str; prevNum = str;
    };
    skip();
    while (i < s.length) {
      const c = s[i];
      if (!/[MmLlHhVvCcSsQqTtAaZz]/.test(c)) L.fail(`The path data has "${c}" where a command letter (M, L, C, Z …) was expected.`);
      i++;
      const k = c.toLowerCase(), n = ARGS[k];
      let first = true;
      do {
        skip();
        const vals = [];
        for (let a = 0; a < n; a++) {
          skip();
          if (k === 'a' && (a === 3 || a === 4)) {
            if (s[i] !== '0' && s[i] !== '1') L.fail('An arc in the path data has a flag that is not 0 or 1.');
            vals.push(s[i]); i++; continue;
          }
          const m = NUM.exec(s.slice(i, i + 64));
          if (!m) {
            if (a === 0 && !first) break;
            L.fail(`The path command "${c}" is missing numbers.`);
          }
          vals.push(m[0]); i += m[0].length;
        }
        if (n && vals.length === 0) break;
        const letter = first ? c : null;
        // A repeated command letter can be left out (after M the implicit command is L).
        const implicit = !first || (prevCmd === c && k !== 'm' && k !== 'z');
        if (letter && !implicit) { out += letter; prevNum = null; }
        vals.forEach((v, idx) => {
          if (k === 'a' && (idx === 3 || idx === 4)) { emit(v); return; }
          emit(fmtNum(Number(v), decimals));
        });
        if (first) prevCmd = c === 'M' ? 'L' : c === 'm' ? 'l' : c;
        first = false;
        skip();
      } while (n && i < s.length && !/[A-Za-z]/.test(s[i]));
      if (!n) prevCmd = c;
    }
    return out;
  }

  function roundList(v, decimals) {
    return String(v).trim().split(/[\s,]+/).map(x => { if (!NUM.test(x) || NUM.exec(x)[0] !== x) L.fail(`"${x}" in a points list is not a number.`); return fmtNum(Number(x), decimals); }).join(' ');
  }
  const LENGTH_ATTRS = new Set(['x', 'y', 'width', 'height', 'cx', 'cy', 'r', 'rx', 'ry', 'x1', 'y1', 'x2', 'y2', 'stroke-width', 'fx', 'fy', 'dx', 'dy']);

  /** Optimises SVG text; returns { svg, removed: {kind: count}, notes }. */
  function optimize(src, o) {
    const opts = Object.assign({ comments: true, metadata: true, titles: false, decimals: null }, o || {});
    const tree = parse(src);
    const removed = {};
    const count = k => { removed[k] = (removed[k] || 0) + 1; };
    const usedPrefixes = new Set();

    function isEditorName(name) { const p = name.split(':'); return p.length === 2 && EDITOR_PREFIXES.includes(p[0]); }

    function clean(node, preserve) {
      const out = [];
      for (const c of node.children) {
        if (c.type === 'comment') { if (opts.comments) { count('comments'); continue; } out.push(c); continue; }
        if (c.type === 'pi') { if (/^<\?xml\s/.test(c.raw)) { count('XML declaration'); continue; } out.push(c); continue; }
        if (c.type === 'doctype') { if (!/\[/.test(c.raw)) { count('DOCTYPE'); continue; } out.push(c); continue; }
        if (c.type === 'text') {
          if (preserve) { out.push(c); continue; }
          if (!c.raw.trim()) { if (c.raw.length) count('whitespace between tags'); continue; }
          out.push({ type: 'text', raw: c.raw.replace(/\s+/g, ' ').trim() });
          continue;
        }
        if (c.type === 'cdata') { out.push(c); continue; }
        // element
        if (opts.metadata && (c.name === 'metadata' || isEditorName(c.name))) { count(c.name === 'metadata' ? '<metadata> blocks' : 'editor-only elements'); continue; }
        if (opts.titles && (c.name === 'title' || c.name === 'desc')) { count('<title>/<desc>'); continue; }
        const keep = preserve || KEEP_SPACE.has(c.name);
        const attrs = [];
        for (const a of c.attrs) {
          if (opts.metadata && isEditorName(a.name)) { count('editor attributes'); continue; }
          if (opts.metadata && a.name === 'data-name') { count('editor attributes'); continue; }
          let value = a.value;
          if (!keep) value = value.replace(/\s+/g, ' ').trim();
          if (a.name === 'd' && (c.name === 'path' || c.name === 'glyph' || c.name === 'missing-glyph')) value = minifyPath(value, opts.decimals);
          else if (opts.decimals !== null && (a.name === 'points') && (c.name === 'polygon' || c.name === 'polyline')) value = roundList(value, opts.decimals);
          else if (opts.decimals !== null && LENGTH_ATTRS.has(a.name)) {
            const m = /^(-?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)(px|%|em|ex|mm|cm|in|pt|pc)?$/.exec(value);
            if (m) value = fmtNum(Number(m[1]), opts.decimals) + (m[2] || '');
          }
          attrs.push({ name: a.name, value });
        }
        const pres = keep || c.attrs.some(a => a.name === 'xml:space' && a.value === 'preserve');
        const el = { type: 'element', name: c.name, attrs, children: clean(c, pres) };
        out.push(el);
      }
      return out;
    }
    const children = clean(tree, false);
    // Drop namespace declarations whose prefix is no longer used anywhere.
    (function scan(list) {
      for (const n of list) if (n.type === 'element') {
        if (n.name.includes(':')) usedPrefixes.add(n.name.split(':')[0]);
        for (const a of n.attrs) if (a.name.includes(':') && !a.name.startsWith('xmlns:')) usedPrefixes.add(a.name.split(':')[0]);
        scan(n.children);
      }
    })(children);
    (function strip(list) {
      for (const n of list) if (n.type === 'element') {
        n.attrs = n.attrs.filter(a => {
          if (a.name.startsWith('xmlns:') && !usedPrefixes.has(a.name.slice(6)) && a.name !== 'xmlns:xml') { count('unused namespace declarations'); return false; }
          return true;
        });
        strip(n.children);
      }
    })(children);
    const q = v => (v.includes('"') ? `'${v}'` : `"${v}"`);
    function write(list) {
      return list.map(n => {
        if (n.type !== 'element') return n.raw;
        const a = n.attrs.map(x => ` ${x.name}=${q(x.value)}`).join('');
        return n.children.length ? `<${n.name}${a}>${write(n.children)}</${n.name}>` : `<${n.name}${a}/>`;
      }).join('');
    }
    const svg = write(children);
    const root = children.find(n => n.type === 'element');
    const notes = [];
    if (!root.attrs.some(a => a.name === 'viewBox')) notes.push('The <svg> has no viewBox, so it may not scale well; add one like viewBox="0 0 width height".');
    if (!root.attrs.some(a => a.name === 'xmlns')) notes.push('The <svg> has no xmlns="http://www.w3.org/2000/svg"; browsers need it when the file is opened on its own or used in an <img>.');
    return { svg, removed, notes };
  }

  function bytes(s) { return new TextEncoder().encode(s).length; }

  const spec = {
    inputs: [
      { id: 'svg', label: 'SVG code (paste it, or open a file below)', type: 'textarea', rows: 10, wide: true,
        value: '<?xml version="1.0" encoding="UTF-8"?>\n<!-- Created with Inkscape -->\n<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" width="24" height="24" viewBox="0 0 24 24" inkscape:version="1.3">\n  <metadata>\n    <title>Home</title>\n  </metadata>\n  <title>Home icon</title>\n  <path d="M 3.000 12.000 L 12.000 3.000 L 21.000 12.000 L 19.000 12.000 L 19.000 21.000 L 5.000 21.000 L 5.000 12.000 Z" fill="#1e88e5" inkscape:label="roof"/>\n</svg>\n' },
      { id: 'file', label: 'Or open an .svg file', type: 'file', accept: '.svg,image/svg+xml', noSave: true, help: 'Read in this browser, not uploaded. While a file is open it is used instead of the box above; reload the page to go back.' },
      { id: 'decimals', label: 'Round coordinates to', type: 'select', value: 'keep', options: [{ value: 'keep', label: 'Keep every digit (safest)' }, { value: '3', label: '3 decimals' }, { value: '2', label: '2 decimals' }, { value: '1', label: '1 decimal' }, { value: '0', label: 'Whole numbers (small icons only)' }] },
      { id: 'comments', label: 'Remove comments', type: 'checkbox', value: true },
      { id: 'metadata', label: 'Remove editor metadata (Inkscape, Illustrator, Sketch …)', type: 'checkbox', value: true },
      { id: 'titles', label: 'Also remove <title> and <desc> (they help screen readers)', type: 'checkbox', value: false }
    ],
    compute(v) {
      const fromFile = typeof v.file === 'string' && v.file.trim() !== '';
      const src = String(fromFile ? v.file : (v.svg === undefined || v.svg === null ? '' : v.svg)).replace(/^\uFEFF/, '');
      if (!src.trim()) L.fail('Paste SVG code, or open an .svg file.');
      if (bytes(src) > MAX) L.fail('This SVG is over 2 MB. Files that big usually hold embedded photos; this tool is for icons and drawings.');
      const decimals = v.decimals === undefined || v.decimals === '' || v.decimals === 'keep' ? null : L.choice({ 0: 0, 1: 1, 2: 2, 3: 3 }, v.decimals, 'rounding');
      const r = optimize(src, { comments: v.comments !== false, metadata: v.metadata !== false, titles: !!v.titles, decimals });
      const before = bytes(src), after = bytes(r.svg);
      const saved = before - after;
      const rows = Object.keys(r.removed).map(k => [k, r.removed[k]]);
      return {
        items: [
          { label: 'Size after', value: `${L.fmt(after, 0)} bytes (${L.fmt(saved / before * 100, 1)}% smaller)` },
          { label: 'Size before', value: `${L.fmt(before, 0)} bytes${fromFile ? ' (from the file)' : ''}` },
          { label: 'Saved', value: `${L.fmt(saved, 0)} bytes` },
          { label: 'Coordinates', value: decimals === null ? 'kept exactly (path data only shortened)' : `rounded to ${decimals === 0 ? 'whole numbers' : decimals + ' decimal' + (decimals === 1 ? '' : 's')}` }
        ],
        table: { caption: 'What was removed', columns: ['Removed', 'Count'], rows: rows.length ? rows : [['nothing: the file was already clean', 0]] },
        text: r.svg, filename: 'optimized.svg', mime: 'image/svg+xml',
        note: (r.notes.join(' ') + ' Open the result in a browser to check it looks the same' + (decimals !== null && decimals < 2 ? ', especially after heavy rounding' : '') + '. Scripts, styles, ids and links are kept as they are.').trim()
      };
    }
  };
  return { meta, spec, parse, optimize, minifyPath, fmtNum };
});
