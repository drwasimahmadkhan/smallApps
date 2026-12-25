(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'html-to-markdown-converter', name: 'HTML to Markdown Converter', tagline: 'Turn HTML snippets into Markdown',
    features: ['Headings, paragraphs, bold, italic, strikethrough, links and images', 'Nested bullet and numbered lists (with start numbers and task boxes)',
      'Code blocks with their language, inline code, block quotes and tables', 'Inline or reference-style links; Markdown characters in text escaped',
      'Scripts, styles and comments dropped; HTML entities decoded'] };

  const VOID = new Set(['area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'source', 'track', 'wbr']);
  const SKIP = new Set(['head', 'script', 'style', 'noscript', 'template', 'title', 'meta', 'link', 'iframe', 'svg', 'select', 'button', 'object', 'canvas', 'audio', 'video']);
  const RAW = new Set(['script', 'style', 'textarea', 'title']);
  const BLOCK = new Set(['address', 'article', 'aside', 'blockquote', 'body', 'dd', 'details', 'div', 'dl', 'dt', 'fieldset', 'figcaption', 'figure', 'footer', 'form', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6',
    'header', 'hr', 'html', 'li', 'main', 'nav', 'ol', 'p', 'pre', 'section', 'summary', 'table', 'ul', 'tbody', 'thead', 'tfoot', 'tr', 'td', 'th', 'caption']);
  const CLOSES_P = new Set(['address', 'article', 'aside', 'blockquote', 'details', 'div', 'dl', 'fieldset', 'figcaption', 'figure', 'footer', 'form', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'header', 'hr', 'main', 'nav', 'ol', 'p', 'pre', 'section', 'table', 'ul']);
  const ENT = { amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", nbsp: ' ', copy: '©', reg: '®', trade: '™', hellip: '…', mdash: '—', ndash: '–', lsquo: '‘', rsquo: '’',
    ldquo: '“', rdquo: '”', sbquo: '‚', bdquo: '„', bull: '•', middot: '·', laquo: '«', raquo: '»', deg: '°', times: '×', divide: '÷', euro: '€', pound: '£', yen: '¥', cent: '¢',
    sect: '§', para: '¶', plusmn: '±', frac12: '½', frac14: '¼', frac34: '¾', shy: '­', rarr: '→', larr: '←', uarr: '↑', darr: '↓', harr: '↔', hearts: '♥', check: '✓',
    zwj: '‍', zwnj: '‌', ensp: ' ', emsp: ' ', thinsp: ' ', prime: '′', Prime: '″', iexcl: '¡', iquest: '¿', micro: 'µ', sup2: '²', sup3: '³' };

  function decode(s) {
    return String(s).replace(/&(#x[0-9a-f]+|#\d+|[a-z][a-z0-9]*);/gi, (m, e) => {
      if (e[0] === '#') {
        const cp = e[1] === 'x' || e[1] === 'X' ? parseInt(e.slice(2), 16) : parseInt(e.slice(1), 10);
        return cp > 0 && cp <= 0x10ffff && !(cp >= 0xd800 && cp <= 0xdfff) ? String.fromCodePoint(cp) : '�';
      }
      return Object.prototype.hasOwnProperty.call(ENT, e) ? ENT[e] : m;
    });
  }

  function parseAttrs(s) {
    const a = {};
    const re = /([^\s"'>\/=]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'=<>`]+)))?/g;
    let m;
    while ((m = re.exec(s))) a[m[1].toLowerCase()] = decode(m[2] !== undefined ? m[2] : m[3] !== undefined ? m[3] : m[4] !== undefined ? m[4] : '');
    return a;
  }

  /** A forgiving HTML parser: builds a tree, closes <p>, <li>, <td> and <tr> the way browsers do, ignores stray end tags. */
  function parse(html) {
    const root = { tag: '#root', attrs: {}, children: [] };
    const stack = [root];
    const top = () => stack[stack.length - 1];
    const closeOpen = (names, stopAt) => {
      for (let i = stack.length - 1; i > 0; i--) {
        if (names.has(stack[i].tag)) { stack.length = i; return; }
        if (stopAt.has(stack[i].tag)) return;
      }
    };
    const s = String(html);
    const re = /<!--[\s\S]*?(?:-->|$)|<![^>]*>|<\?[^>]*>|<(\/?)([a-zA-Z][\w:-]*)((?:[^>"']|"[^"]*"|'[^']*')*)>/g;
    let last = 0, m;
    const text = t => { if (t) top().children.push({ text: t }); };
    while ((m = re.exec(s))) {
      text(s.slice(last, m.index));
      last = re.lastIndex;
      if (!m[2]) continue; // comment, doctype, processing instruction
      const tag = m[2].toLowerCase();
      if (m[1]) {
        for (let i = stack.length - 1; i > 0; i--) if (stack[i].tag === tag) { stack.length = i; break; }
        continue;
      }
      if (CLOSES_P.has(tag)) closeOpen(new Set(['p']), new Set(['button', 'td', 'th', 'li', 'blockquote', 'div', 'section', 'article']));
      if (tag === 'li') closeOpen(new Set(['li']), new Set(['ul', 'ol']));
      if (tag === 'dt' || tag === 'dd') closeOpen(new Set(['dt', 'dd']), new Set(['dl']));
      if (tag === 'td' || tag === 'th') closeOpen(new Set(['td', 'th']), new Set(['tr', 'table']));
      if (tag === 'tr') { // an open cell first, then its row
        closeOpen(new Set(['td', 'th']), new Set(['tr', 'table']));
        closeOpen(new Set(['tr']), new Set(['table', 'thead', 'tbody', 'tfoot']));
      }
      if (tag === 'thead' || tag === 'tbody' || tag === 'tfoot') {
        closeOpen(new Set(['td', 'th']), new Set(['tr', 'table']));
        closeOpen(new Set(['tr']), new Set(['table', 'thead', 'tbody', 'tfoot']));
        closeOpen(new Set(['thead', 'tbody', 'tfoot']), new Set(['table']));
      }
      const node = { tag, attrs: parseAttrs(m[3]), children: [] };
      top().children.push(node);
      if (RAW.has(tag)) {
        const end = s.toLowerCase().indexOf('</' + tag, last);
        const stop = end < 0 ? s.length : end;
        node.children.push({ text: s.slice(last, stop), raw: true });
        const close = end < 0 ? s.length : s.indexOf('>', end);
        last = close < 0 ? s.length : close + 1;
        re.lastIndex = last;
        continue;
      }
      if (!VOID.has(tag) && !/\/\s*$/.test(m[3])) stack.push(node);
    }
    text(s.slice(last));
    return root;
  }

  function textContent(n) {
    if (n.text !== undefined) return n.raw ? n.text : decode(n.text);
    if (n.tag === 'br') return '\n';
    return n.children.map(textContent).join('');
  }

  const BR = '\u0000';
  function escapeText(t) { return t.replace(/\\/g, '\\\\').replace(/([*_`\[\]])/g, '\\$1').replace(/<(?=[A-Za-z\/!?])/g, '\\<'); }
  function escapeLineStart(t) {
    return t.replace(/^(\s*)([-+])(?= )/, '$1\\$2').replace(/^(\s*)(#{1,6})(?= |$)/, '$1\\$2').replace(/^(\s*)>/, '$1\\>')
      .replace(/^(\s*)(=+)/, '$1\\$2').replace(/^(\s*)(\d+)([.)])(?= |$)/, '$1$2\\$3').replace(/^(\s*)~~~/, '$1\\~~~');
  }
  function codeSpan(t) {
    const runs = (t.match(/`+/g) || []).map(x => x.length);
    let n = 1; while (runs.includes(n)) n++;
    const f = '`'.repeat(n);
    return f + (/^`|`$|^ .* $/.test(t) && t.trim() ? ' ' + t + ' ' : t) + f;
  }
  function wrapMarks(inner, mark) { // spaces and line breaks (BR) at the edges go outside the marks, or Markdown ignores them
    const m = /^([\s\0]*)([\s\S]*?)([\s\0]*)$/.exec(inner);
    return m[2] ? m[1] + mark + m[2] + mark + m[3] : inner;
  }
  function url(u) { const s = String(u).trim(); return /[\s()<>]/.test(s) ? '<' + s.replace(/</g, '%3C').replace(/>/g, '%3E') + '>' : s; }
  function title(t) { return t ? ' "' + t.replace(/"/g, '\\"') + '"' : ''; }

  function inline(n, ctx) {
    if (n.text !== undefined) {
      const t = (n.raw ? n.text : decode(n.text)).replace(/[ \t\n\r\f]+/g, ' ');
      return ctx.escape ? escapeText(t) : t;
    }
    const tag = n.tag;
    if (SKIP.has(tag)) return '';
    const kids = () => n.children.map(c => inline(c, ctx)).join('');
    switch (tag) {
      case 'br': return BR;
      case 'strong': case 'b': return wrapMarks(kids(), ctx.strong);
      case 'em': case 'i': case 'cite': case 'dfn': return wrapMarks(kids(), ctx.em);
      case 'del': case 's': case 'strike': return wrapMarks(kids(), '~~');
      case 'code': case 'kbd': case 'samp': case 'tt': { const t = textContent(n).replace(/[ \t\n\r\f]+/g, ' '); return t ? codeSpan(t) : ''; }
      case 'img': {
        const src = n.attrs.src;
        if (!src) return '';
        ctx.stats.images++;
        return `![${(n.attrs.alt || '').replace(/[\[\]]/g, '\\$&')}](${url(src)}${title(n.attrs.title)})`;
      }
      case 'a': {
        const text = kids();
        const href = n.attrs.href;
        if (!href || /^javascript:/i.test(href.trim())) return text;
        ctx.stats.links++;
        if (!text.trim()) return '<' + href.trim() + '>';
        if (ctx.links === 'reference') {
          const key = href.trim() + '\u0001' + (n.attrs.title || '');
          if (!ctx.refs.has(key)) ctx.refs.set(key, { n: ctx.refs.size + 1, href: href.trim(), title: n.attrs.title || '' });
          return wrapMarks(text, '').replace(/^(\s*)([\s\S]*?)(\s*)$/, (x, a, b, c) => `${a}[${b}][${ctx.refs.get(key).n}]${c}`);
        }
        return text.replace(/^(\s*)([\s\S]*?)(\s*)$/, (x, a, b, c) => `${a}[${b}](${url(href)}${title(n.attrs.title)})${c}`);
      }
      case 'input': return n.attrs.type === 'checkbox' ? (n.attrs.checked !== undefined ? '[x] ' : '[ ] ') : '';
      default: return BLOCK.has(tag) ? ' ' + kids() + ' ' : kids();
    }
  }

  /** Tidy an inline run into one paragraph: collapse spaces, turn <br> into a hard line break, escape line starts. */
  function paragraph(s, ctx) {
    const lines = s.replace(/ +/g, ' ').split(BR).map(l => l.trim());
    while (lines.length && !lines[lines.length - 1]) lines.pop();
    while (lines.length && !lines[0]) lines.shift();
    if (!lines.length) return '';
    return lines.map(l => ctx.escape ? escapeLineStart(l) : l).join('  \n');
  }

  function indent(text, pad) { return text.split('\n').map((l, i) => (i && l ? pad + l : l)).join('\n'); }

  /** Render child nodes as a list of blocks {md, list}. Inline runs between blocks become paragraphs. */
  function blocks(children, ctx) {
    const out = [];
    let buf = '';
    const flush = () => { const p = paragraph(buf, ctx); if (p) out.push({ md: p }); buf = ''; };
    for (const c of children) {
      if (c.text !== undefined || !BLOCK.has(c.tag) || SKIP.has(c.tag)) { buf += inline(c, ctx); continue; }
      flush();
      const b = block(c, ctx);
      if (b && b.md.trim()) out.push(b);
    }
    flush();
    return out;
  }
  /** Blocks are separated by a blank line; inside a list item a nested list follows its text directly. */
  function join(bs, inItem) { return bs.map((b, i) => (i ? (inItem && b.list && !bs[i - 1].list ? '\n' : '\n\n') : '') + b.md).join(''); }

  function block(n, ctx) {
    const tag = n.tag;
    if (/^h[1-6]$/.test(tag)) {
      const t = paragraph(n.children.map(c => inline(c, ctx)).join(''), ctx).replace(/ {2}\n/g, ' ');
      if (!t) return null;
      ctx.stats.headings++;
      return { md: '#'.repeat(+tag[1]) + ' ' + t };
    }
    if (tag === 'hr') return { md: '---' };
    if (tag === 'pre') {
      let code = textContent(n).replace(/^\n/, '').replace(/\n$/, '');
      const codeEl = n.children.find(c => c.tag === 'code');
      const cls = ((codeEl && codeEl.attrs.class) || '') + ' ' + (n.attrs.class || '');
      const lang = (/(?:^|\s)(?:language|lang)-([\w+#.-]+)/.exec(cls) || [])[1] || '';
      const runs = (code.match(/`{3,}/g) || []).map(x => x.length);
      const fence = '`'.repeat(Math.max(3, ...runs.map(x => x + 1)));
      ctx.stats.code++;
      return { md: fence + lang + '\n' + code + '\n' + fence };
    }
    if (tag === 'ul' || tag === 'ol') {
      ctx.stats.lists++;
      const items = n.children.filter(c => c.tag === 'li' || (c.text === undefined && !SKIP.has(c.tag)) || (c.text !== undefined && decode(c.text).trim()));
      let k = tag === 'ol' ? parseInt(n.attrs.start, 10) : 0;
      if (tag === 'ol' && !Number.isFinite(k)) k = 1;
      const md = items.map(li => {
        const marker = tag === 'ol' ? (k++) + '.' : ctx.bullet;
        const body = join(blocks(li.tag === 'li' ? li.children : [li], ctx), true);
        return marker + ' ' + indent(body, ' '.repeat(marker.length + 1));
      }).join('\n');
      return { md, list: true };
    }
    if (tag === 'blockquote') {
      const inner = join(blocks(n.children, ctx));
      return { md: inner.split('\n').map(l => l ? '> ' + l : '>').join('\n') };
    }
    if (tag === 'table') {
      const rows = [];
      let caption = '';
      const walk = el => el.children.forEach(c => {
        if (c.tag === 'tr') rows.push(c.children.filter(x => x.tag === 'td' || x.tag === 'th'));
        else if (c.tag === 'caption') caption = paragraph(inline(c, ctx), ctx);
        else if (c.tag === 'thead' || c.tag === 'tbody' || c.tag === 'tfoot') walk(c);
      });
      walk(n);
      if (!rows.length) return null;
      ctx.stats.tables++;
      const cols = Math.max(...rows.map(r => r.length), 1);
      const cell = c => paragraph(c.children.map(x => inline(x, ctx)).join(''), ctx).replace(/ {2}\n/g, '<br>').replace(/\|/g, '\\|');
      const lines = rows.map(r => '| ' + Array.from({ length: cols }, (_, i) => (r[i] ? cell(r[i]) : '')).join(' | ') + ' |');
      lines.splice(1, 0, '| ' + Array(cols).fill('---').join(' | ') + ' |');
      return { md: (caption ? caption + '\n\n' : '') + lines.join('\n') };
    }
    return { md: join(blocks(n.children, ctx)) };
  }

  function convert(html, opts) {
    const o = opts || {};
    if (!String(html || '').trim()) L.fail('Paste some HTML to convert.');
    if (String(html).length > 2000000) L.fail('The HTML is too long (over 2,000,000 characters).');
    const ctx = { escape: o.escape !== false, bullet: o.bullet || '-', strong: o.emphasis === '_' ? '__' : '**', em: o.emphasis === '_' ? '_' : '*',
      links: o.links || 'inline', refs: new Map(), stats: { headings: 0, links: 0, images: 0, lists: 0, tables: 0, code: 0 } };
    if (!['-', '*', '+'].includes(ctx.bullet)) L.fail('Choose a bullet character: -, * or +.');
    if (!['inline', 'reference'].includes(ctx.links)) L.fail('Choose inline or reference links.');
    let md = join(blocks(parse(html).children, ctx)).replace(/^\n+|\s+$/g, '');
    if (!md) L.fail('No text, links or images found in this HTML (only empty tags, scripts, styles or comments).');
    if (ctx.refs.size) md += '\n\n' + [...ctx.refs.values()].map(r => `[${r.n}]: ${url(r.href)}${title(r.title)}`).join('\n');
    return { markdown: md, stats: ctx.stats };
  }

  const SAMPLE = '<h1>Ramzan timetable</h1>\n<p>Sehri and iftar times for <strong>Lahore</strong>. See the <a href="https://example.com/timings" title="Full list">full list</a>.</p>\n<ul>\n  <li>Bring dates &amp; water</li>\n  <li>Check <em>local</em> times\n    <ul><li>Times change daily</li></ul>\n  </li>\n</ul>\n<table>\n  <tr><th>Day</th><th>Sehri</th><th>Iftar</th></tr>\n  <tr><td>1</td><td>04:52</td><td>18:01</td></tr>\n</table>\n<pre><code class="language-bash">curl -s https://example.com/api</code></pre>';

  const spec = {
    inputs: [
      { id: 'html', label: 'HTML', type: 'textarea', rows: 12, value: SAMPLE, wide: true },
      { id: 'bullet', label: 'Bullet character', type: 'select', value: '-', options: [{ value: '-', label: '- dash' }, { value: '*', label: '* asterisk' }, { value: '+', label: '+ plus' }] },
      { id: 'emphasis', label: 'Bold and italic', type: 'select', value: '*', options: [{ value: '*', label: '**bold** and *italic*' }, { value: '_', label: '__bold__ and _italic_' }] },
      { id: 'links', label: 'Links', type: 'select', value: 'inline', options: [{ value: 'inline', label: 'Inline [text](url)' }, { value: 'reference', label: 'Reference [text][1] with a list at the end' }] },
      { id: 'escape', label: 'Escape Markdown characters (* _ [ ] #) in the text', type: 'checkbox', value: true }
    ],
    compute(v) {
      const r = convert(v.html, v);
      const s = r.stats;
      return {
        items: [{ label: 'Markdown characters', value: L.fmt(r.markdown.length, 0) }, { label: 'Headings', value: String(s.headings) }, { label: 'Links', value: String(s.links) },
          { label: 'Images', value: String(s.images) }, { label: 'Lists', value: String(s.lists) }, { label: 'Tables', value: String(s.tables) }, { label: 'Code blocks', value: String(s.code) }],
        text: r.markdown, filename: 'converted.md', mime: 'text/markdown',
        note: 'Tables become GitHub-style Markdown tables; merged cells (colspan) and styling cannot be kept. Forms, scripts and embedded media are left out.'
      };
    }
  };
  return { meta, spec, convert, parse, decode };
});
