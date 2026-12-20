(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'xml-formatter', name: 'XML Formatter', tagline: 'Pretty-print and validate XML',
    features: ['Checks XML is well-formed and points to the line and column of a mistake', 'Indents with 2 or 4 spaces or tabs, or minifies', 'Never changes your data: text, CDATA and mixed content are kept exactly', 'Respects xml:space="preserve"', 'Counts elements, attributes and depth'] };
  const NAME_START = /[A-Za-z_:À-ÖØ-öø-˿Ͱ-ͽͿ-῿\u200C\u200D⁰-↏Ⰰ-⿯、-퟿豈-﷏ﷰ-�]/;
  const NAME_CHAR = /[A-Za-z0-9_:.\-·À-ÖØ-öø-ͽͿ-῿\u200C\u200D‿⁀⁰-↏Ⰰ-⿯、-퟿豈-﷏ﷰ-�]/;

  /** Parse into a tree. Throws a friendly error with line and column for anything not well-formed. */
  function parse(src) {
    const s = String(src).replace(/^\uFEFF/, '');
    let i = 0;
    const where = at => { const before = s.slice(0, at); const line = before.split('\n').length; return `Line ${line}, column ${at - before.lastIndexOf('\n')}`; };
    const err = (msg, at) => L.fail(`${where(at === undefined ? i : at)}: ${msg}`);
    const bad = /[\x00-\x08\x0B\x0C\x0E-\x1F￾￿]/.exec(s);
    if (bad) err(`character U+${bad[0].charCodeAt(0).toString(16).toUpperCase().padStart(4, '0')} is not allowed in XML.`, bad.index);
    let hasDoctypeEntities = false;
    function name() {
      const st = i;
      if (!NAME_START.test(s[i] || '')) err(`expected a name but found ${s[i] === undefined ? 'the end' : '"' + s[i] + '"'}.`);
      i++;
      while (i < s.length && NAME_CHAR.test(s[i])) i++;
      return s.slice(st, i);
    }
    function ws() { while (i < s.length && /[ \t\r\n]/.test(s[i])) i++; }
    function checkRefs(text, at) {
      const re = /&([^;&<\s]*);?/g; let m;
      while ((m = re.exec(text))) {
        const pos = at + m.index, ref = m[1], closed = m[0].endsWith(';');
        if (!closed) err('"&" must be written as &amp; (or start an entity like &lt;).', pos);
        if (/^#x[0-9a-fA-F]+$/.test(ref) || /^#[0-9]+$/.test(ref)) {
          const c = ref[1] === 'x' ? parseInt(ref.slice(2), 16) : parseInt(ref.slice(1), 10);
          if (!(c === 9 || c === 10 || c === 13 || (c >= 0x20 && c <= 0xD7FF) || (c >= 0xE000 && c <= 0xFFFD) || (c >= 0x10000 && c <= 0x10FFFF))) err(`&${ref}; is not a character allowed in XML.`, pos);
        } else if (!['lt', 'gt', 'amp', 'quot', 'apos'].includes(ref)) {
          if (!/^[A-Za-z_:][\w.:-]*$/.test(ref)) err('"&" must be written as &amp; (or start an entity like &lt;).', pos);
          if (!hasDoctypeEntities) err(`&${ref}; is not defined. XML only knows &lt; &gt; &amp; &quot; &apos; (HTML names like &nbsp; need a DOCTYPE).`, pos);
        }
      }
    }
    const doc = { prolog: [], root: null, epilog: [] };
    const stack = [];
    let elements = 0, attributes = 0, maxDepth = 0;
    const push = node => { if (stack.length) stack[stack.length - 1].children.push(node); else (doc.root ? doc.epilog : doc.prolog).push(node); };
    while (i < s.length) {
      if (s.startsWith('<?', i)) {
        const st = i; i += 2;
        const target = name();
        const end = s.indexOf('?>', i);
        if (end < 0) err('this processing instruction is never closed with ?>.', st);
        if (target.toLowerCase() === 'xml' && st !== 0) err('the <?xml …?> declaration must be the very first thing in the file.', st);
        push({ type: 'pi', raw: s.slice(st, end + 2) }); i = end + 2;
      } else if (s.startsWith('<!--', i)) {
        const st = i, end = s.indexOf('-->', i + 4);
        if (end < 0) err('this comment is never closed with -->.', st);
        const body = s.slice(i + 4, end);
        if (body.includes('--') || body.endsWith('-')) err('"--" is not allowed inside a comment.', st);
        push({ type: 'comment', raw: s.slice(st, end + 3) }); i = end + 3;
      } else if (s.startsWith('<![CDATA[', i)) {
        if (!stack.length) err('CDATA sections are only allowed inside an element.');
        const st = i, end = s.indexOf(']]>', i);
        if (end < 0) err('this CDATA section is never closed with ]]>.', st);
        push({ type: 'cdata', raw: s.slice(st, end + 3) }); i = end + 3;
      } else if (s.startsWith('<!DOCTYPE', i)) {
        if (stack.length || doc.root) err('<!DOCTYPE> must come before the root element.');
        const st = i; let depth = 0, q = null;
        for (i += 9; i < s.length; i++) {
          const c = s[i];
          if (q) { if (c === q) q = null; } else if (c === '"' || c === "'") q = c; else if (c === '[') depth++; else if (c === ']') depth--; else if (c === '>' && depth === 0) break;
        }
        if (i >= s.length) err('this <!DOCTYPE> is never closed.', st);
        const raw = s.slice(st, i + 1);
        hasDoctypeEntities = /<!ENTITY|SYSTEM|PUBLIC/.test(raw);
        push({ type: 'doctype', raw }); i++;
      } else if (s.startsWith('</', i)) {
        const st = i; i += 2;
        const n = name(); ws();
        if (s[i] !== '>') err(`expected ">" to close </${n}.`);
        i++;
        const open = stack.pop();
        if (!open) err(`closing tag </${n}> has no matching opening tag.`, st);
        if (open.name !== n) err(`closing tag </${n}> does not match <${open.name}> opened on ${where(open.start).split(',')[0].toLowerCase()}.`, st);
        open.end = i;
      } else if (s[i] === '<') {
        const st = i; i++;
        if (!stack.length && doc.root) err('only one root element is allowed; this one starts after the first has closed.', st);
        const el = { type: 'element', name: name(), attrs: [], children: [], start: st, selfClosing: false };
        elements++;
        for (;;) {
          const before = i; ws();
          if (s[i] === '>' || s.startsWith('/>', i)) break;
          if (i >= s.length) err(`the tag <${el.name}> is never closed with >.`, st);
          if (before === i) err(`put a space between attributes in <${el.name}>.`);
          const an = name(); ws();
          if (s[i] !== '=') err(`attribute "${an}" needs a value, like ${an}="…".`);
          i++; ws();
          const qc = s[i];
          if (qc !== '"' && qc !== "'") err(`the value of "${an}" must be in quotes.`);
          const vEnd = s.indexOf(qc, i + 1);
          if (vEnd < 0) err(`the value of "${an}" is never closed with ${qc}.`);
          const val = s.slice(i + 1, vEnd);
          if (val.includes('<')) err(`"<" is not allowed inside the value of "${an}"; write &lt;.`, i + 1 + val.indexOf('<'));
          checkRefs(val, i + 1);
          if (el.attrs.some(a => a[0] === an)) err(`attribute "${an}" appears twice in <${el.name}>.`);
          el.attrs.push([an, val, qc]); attributes++;
          i = vEnd + 1;
        }
        if (!stack.length) doc.root = el; else push(el);
        if (s[i] === '/') { el.selfClosing = true; i += 2; el.end = i; } else { i++; stack.push(el); maxDepth = Math.max(maxDepth, stack.length); }
        maxDepth = Math.max(maxDepth, stack.length + (el.selfClosing ? 1 : 0));
      } else {
        const st = i, end = s.indexOf('<', i);
        i = end < 0 ? s.length : end;
        const text = s.slice(st, i);
        if (!stack.length) { if (text.trim()) err(`text "${text.trim().slice(0, 20)}" is outside the root element.`, st + text.search(/\S/)); continue; }
        if (text.includes(']]>')) err('"]]>" is not allowed in text; write ]]&gt;.', st + text.indexOf(']]>'));
        checkRefs(text, st);
        push({ type: 'text', raw: text });
      }
    }
    if (stack.length) { const open = stack[stack.length - 1]; err(`<${open.name}> is never closed.`, open.start); }
    if (!doc.root) L.fail('There is no root element. Paste some XML like <note>…</note>.');
    return { doc, src: s, stats: { elements, attributes, maxDepth } };
  }

  function openTag(el) { return '<' + el.name + el.attrs.map(a => ' ' + a[0] + '=' + a[2] + a[1] + a[2]).join('') + (el.selfClosing ? '/>' : '>'); }

  function format(text, o) {
    const { doc, src, stats } = parse(text);
    if (stats.maxDepth > 1000) L.fail('The XML is nested more than 1,000 levels deep, which this formatter does not handle.');
    const unit = o.indent === 'tab' ? '\t' : ' '.repeat(o.indent === '4' ? 4 : 2);
    const minify = o.mode === 'minify';
    const out = [];
    const keep = n => o.comments !== false || n.type !== 'comment';
    function inline(el) {   // exact source of an element, for mixed or preserved content
      return src.slice(el.start, el.end);
    }
    function emit(el, depth, preserve) {
      const pad = minify ? '' : unit.repeat(depth);
      const pres = preserve || el.attrs.some(a => a[0] === 'xml:space' && a[1] === 'preserve');
      if (el.selfClosing) { out.push(pad + openTag(el)); return; }
      const kids = el.children.filter(keep);
      const hasEl = kids.some(k => k.type === 'element' || k.type === 'comment' || k.type === 'pi');
      const hasText = kids.some(k => (k.type === 'text' && k.raw.trim()) || k.type === 'cdata');
      if (pres || (hasEl && hasText)) {
        let raw = inline(el);
        if (o.comments === false) raw = raw.replace(/<!--[\s\S]*?-->/g, '');
        out.push(pad + raw); return;
      }
      if (!hasEl) { out.push(pad + openTag(el) + kids.map(k => k.raw).join('') + '</' + el.name + '>'); return; }
      out.push(pad + openTag(el));
      for (const k of kids) {
        if (k.type === 'element') emit(k, depth + 1, pres);
        else if (k.type !== 'text') out.push((minify ? '' : unit.repeat(depth + 1)) + k.raw);
      }
      out.push(pad + '</' + el.name + '>');
    }
    for (const n of doc.prolog.filter(keep)) out.push(n.raw);
    emit(doc.root, 0, false);
    for (const n of doc.epilog.filter(keep)) out.push(n.raw);
    return { text: minify ? out.join('') : out.join('\n') + '\n', stats, root: doc.root.name };
  }

  const spec = {
    inputs: [
      { id: 'xml', label: 'XML', type: 'textarea', rows: 10, wide: true,
        value: '<?xml version="1.0" encoding="UTF-8"?><invoice id="INV-1042" currency="PKR"><customer><name>Ayesha Khan</name><city>Lahore</city></customer><items><item sku="T-01" qty="2">Chai &amp; biscuits</item><item sku="S-07" qty="4"/></items><note>Deliver <b>after</b> 5 pm</note></invoice>' },
      { id: 'mode', label: 'Action', type: 'select', value: 'pretty', options: [{ value: 'pretty', label: 'Pretty-print' }, { value: 'minify', label: 'Minify (one line)' }] },
      { id: 'indent', label: 'Indent', type: 'select', value: '2', options: [{ value: '2', label: '2 spaces' }, { value: '4', label: '4 spaces' }, { value: 'tab', label: 'Tab' }] },
      { id: 'comments', label: 'Keep comments', type: 'checkbox', value: true }
    ],
    compute(v) {
      const text = String(v.xml === undefined ? '' : v.xml);
      if (!text.trim()) L.fail('Paste some XML to format.');
      if (text.length > 5000000) L.fail('The XML is too large (over 5,000,000 characters).');
      if (v.mode !== 'pretty' && v.mode !== 'minify') L.fail('Choose pretty-print or minify.');
      const r = format(text, v);
      return {
        items: [{ label: 'Result', value: 'Well-formed XML ✓' }, { label: 'Root element', value: '<' + r.root + '>' }, { label: 'Elements', value: String(r.stats.elements) },
          { label: 'Attributes', value: String(r.stats.attributes) }, { label: 'Deepest nesting', value: String(r.stats.maxDepth) }, { label: 'Characters', value: `${text.length} → ${r.text.length}` }],
        text: r.text, filename: 'formatted.xml', mime: 'application/xml',
        note: 'Checks that the XML is well-formed (tags, quotes, entities). It does not check it against a schema (XSD or DTD). Text inside elements that also hold child elements is kept exactly as written.'
      };
    }
  };
  return { meta, spec, parse, format };
});
