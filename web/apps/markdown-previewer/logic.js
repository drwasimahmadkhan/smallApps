(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'markdown-previewer', name: 'Markdown Previewer', tagline: 'Write Markdown and see the rendered HTML',
    features: ['Headings, lists (nested and task lists), quotes, code blocks, tables, links and images', 'GitHub extras: tables, ~~strikethrough~~, task lists, bare links', 'Output as an HTML snippet, a full page, or a plain-text reading view', 'Safe: raw HTML and javascript: links are neutralised', 'Outline of headings with anchor links'] };

  const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  const escText = s => String(s).replace(/&(?!(#\d{1,7}|#x[0-9a-f]{1,6}|[a-z][a-z0-9]{1,31});)/gi, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  const SAFE_SCHEMES = /^(https?|mailto|tel|ftp):/i;
  function safeUrl(u, stats) {
    const raw = String(u).trim().replace(/^<|>$/g, '');
    const probe = raw.replace(/[\x00-\x20]/g, '');
    if (/^[a-z][a-z0-9+.-]*:/i.test(probe) && !SAFE_SCHEMES.test(probe)) { stats.blocked++; return '#'; }
    return raw.replace(/ /g, '%20');
  }

  // ---------- inline ----------
  function makeInline(refs, stats) {
    let store = [];
    const ph = html => '\u0000' + (store.push(html) - 1) + '\u0000';
    function titleAttr(t) { return t ? ' title="' + esc(t.slice(1, -1)) + '"' : ''; }
    function inner(text) {
      let s = text;
      s = s.replace(/(`+)([\s\S]*?[^`])\1(?!`)/g, (m, ticks, code) => {
        let c = code.replace(/\n/g, ' ');
        if (/^ [\s\S]* $/.test(c) && c.trim()) c = c.slice(1, -1);
        return ph('<code>' + esc(c) + '</code>');
      });
      s = s.replace(/\\([!"#$%&'()*+,\-./:;<=>?@[\\\]^_`{|}~])/g, (m, c) => ph(esc(c)));
      s = s.replace(/<((?:https?|mailto|ftp):[^\s<>]*)>/gi, (m, u) => ph('<a href="' + esc(safeUrl(u, stats)) + '">' + esc(u) + '</a>'));
      s = s.replace(/<([^\s@<>]+@[^\s@<>]+\.[^\s@<>]+)>/g, (m, e) => ph('<a href="mailto:' + esc(e) + '">' + esc(e) + '</a>'));
      const DEST = '(<[^>\\n]*>|[^\\s()]*(?:\\([^\\s()]*\\)[^\\s()]*)*)';
      const TITLE = '(?:\\s+("[^"]*"|\'[^\']*\'|\\([^)]*\\)))?';
      s = s.replace(new RegExp('!\\[((?:[^\\[\\]]|\\[[^\\[\\]]*\\])*)\\]\\(\\s*' + DEST + TITLE + '\\s*\\)', 'g'), (m, alt, url, title) => {
        stats.images++;
        return ph('<img src="' + esc(safeUrl(url, stats)) + '" alt="' + esc(plain(alt)) + '"' + titleAttr(title) + ' />');
      });
      s = s.replace(new RegExp('\\[((?:[^\\[\\]]|\\[[^\\[\\]]*\\])*)\\]\\(\\s*' + DEST + TITLE + '\\s*\\)', 'g'), (m, txt, url, title) => {
        stats.links++;
        return ph('<a href="' + esc(safeUrl(url, stats)) + '"' + titleAttr(title) + '>' + inner(txt) + '</a>');
      });
      s = s.replace(/(!?)\[((?:[^\[\]]|\[[^\[\]]*\])*)\](?:\[([^\]]*)\])?/g, (m, bang, txt, label) => {
        const key = (label ? label : txt).trim().toLowerCase().replace(/\s+/g, ' ');
        const ref = refs.get(key);
        if (!ref) return m;
        if (bang) { stats.images++; return ph('<img src="' + esc(safeUrl(ref.url, stats)) + '" alt="' + esc(plain(txt)) + '"' + (ref.title ? ' title="' + esc(ref.title) + '"' : '') + ' />'); }
        stats.links++;
        return ph('<a href="' + esc(safeUrl(ref.url, stats)) + '"' + (ref.title ? ' title="' + esc(ref.title) + '"' : '') + '>' + inner(txt) + '</a>');
      });
      s = s.replace(/(^|[\s(])((?:https?:\/\/|www\.)[^\s<\u0000]*[^\s<.,:;"'!?)\]*_~\u0000])/gi, (m, pre, u) => {
        stats.links++;
        return pre + ph('<a href="' + esc(safeUrl(/^www\./i.test(u) ? 'http://' + u : u, stats)) + '">' + esc(u) + '</a>');
      });
      s = escText(s);
      s = s.replace(/\*\*\*(?=\S)([\s\S]*?\S)\*\*\*/g, '<em><strong>$1</strong></em>')
        .replace(/\*\*(?=\S)([\s\S]*?\S)\*\*/g, '<strong>$1</strong>')
        .replace(/(^|[^\p{L}\p{N}_])__(?=\S)([\s\S]*?\S)__(?![\p{L}\p{N}_])/gu, '$1<strong>$2</strong>')
        .replace(/\*(?=[^\s*])([\s\S]*?[^\s*])\*/g, '<em>$1</em>')
        .replace(/(^|[^\p{L}\p{N}_])_(?=[^\s_])([\s\S]*?[^\s_])_(?![\p{L}\p{N}_])/gu, '$1<em>$2</em>')
        .replace(/~~(?=\S)([\s\S]*?\S)~~/g, '<del>$1</del>');
      s = s.replace(/(?: {2,}|\\)\n/g, '<br />\n').replace(/ +\n/g, '\n');
      return s;
    }
    function plain(text) { return String(text).replace(/[*_~`]/g, '').replace(/!?\[([^\]]*)\]\([^)]*\)/g, '$1'); }
    return function inline(text) {
      store = [];
      let s = inner(text);
      for (let k = 0; k < 10 && s.includes('\u0000'); k++) s = s.replace(/\u0000(\d+)\u0000/g, (m, n) => store[+n]);
      return s;
    };
  }

  // ---------- blocks ----------
  const RE = {
    fence: /^( {0,3})(`{3,}|~{3,})\s*([^`\s]*)[^`]*$/,
    atx: /^ {0,3}(#{1,6})(?:[ \t]+(.*?))?(?:[ \t]+#+)?[ \t]*$/,
    hr: /^ {0,3}(?:(?:\*[ \t]*){3,}|(?:-[ \t]*){3,}|(?:_[ \t]*){3,})$/,
    quote: /^ {0,3}>/,
    item: /^( {0,3})([-*+]|\d{1,9}[.)])([ \t]+|$)(.*)$/,
    tableSep: /^ {0,3}\|?[ \t]*:?-+:?[ \t]*(\|[ \t]*:?-+:?[ \t]*)*\|?[ \t]*$/,
    setext1: /^ {0,3}=+[ \t]*$/, setext2: /^ {0,3}-+[ \t]*$/
  };
  const blank = l => /^[ \t]*$/.test(l);
  function splitRow(line) {
    let s = line.trim();
    if (s.startsWith('|')) s = s.slice(1);
    if (s.endsWith('|') && !s.endsWith('\\|')) s = s.slice(0, -1);
    const cells = []; let cur = '';
    for (let i = 0; i < s.length; i++) {
      if (s[i] === '\\' && s[i + 1] === '|') { cur += '\\|'; i++; } else if (s[i] === '|') { cells.push(cur.trim()); cur = ''; } else cur += s[i];
    }
    cells.push(cur.trim());
    return cells;
  }
  function startsBlock(line) {
    return RE.fence.test(line) || RE.atx.test(line) || RE.hr.test(line) || RE.quote.test(line) || (() => { const m = RE.item.exec(line); return m && m[4].trim() && (!/\d/.test(m[2]) || /^1[.)]$/.test(m[2])); })();
  }

  function parseBlocks(lines, ctx) {
    const out = [];
    let i = 0;
    while (i < lines.length) {
      const line = lines[i];
      if (blank(line)) { i++; continue; }
      let m;
      if ((m = RE.fence.exec(line)) && !(m[2][0] === '`' && m[3].includes('`'))) {
        const ind = m[1].length, ch = m[2][0], len = m[2].length, info = m[3];
        const body = []; i++;
        while (i < lines.length && !new RegExp('^ {0,3}' + (ch === '`' ? '`' : '~') + '{' + len + ',}[ \\t]*$').test(lines[i])) {
          body.push(lines[i].replace(new RegExp('^ {0,' + ind + '}'), '')); i++;
        }
        i++;
        out.push({ type: 'code', html: '<pre><code' + (info ? ' class="language-' + esc(info) + '"' : '') + '>' + esc(body.join('\n') + (body.length ? '\n' : '')) + '</code></pre>\n' });
        continue;
      }
      if ((m = RE.atx.exec(line))) {
        const level = m[1].length, text = (m[2] || '').trim();
        ctx.headings.push({ level, inner: ctx.inline(text) });
        out.push({ type: 'h', heading: ctx.headings[ctx.headings.length - 1] });
        i++; continue;
      }
      if (RE.hr.test(line)) { out.push({ type: 'hr', html: '<hr />\n' }); i++; continue; }
      if (RE.quote.test(line)) {
        const inner = [];
        while (i < lines.length && !blank(lines[i]) && (RE.quote.test(lines[i]) || (inner.length && !startsBlock(lines[i])))) {
          inner.push(lines[i].replace(/^ {0,3}> ?/, '')); i++;
        }
        out.push({ type: 'quote', html: '<blockquote>\n' + render(parseBlocks(inner, Object.assign({}, ctx, { tight: false })), false) + '</blockquote>\n' });
        continue;
      }
      if ((m = RE.item.exec(line))) { const r = parseList(lines, i, ctx); out.push(r.block); i = r.next; continue; }
      if (/^( {4}|\t)/.test(line)) {
        const body = [];
        while (i < lines.length && (/^( {4}|\t)/.test(lines[i]) || blank(lines[i]))) { body.push(lines[i].replace(/^( {4}|\t)/, '')); i++; }
        while (body.length && blank(body[body.length - 1])) body.pop();
        out.push({ type: 'code', html: '<pre><code>' + esc(body.join('\n') + '\n') + '</code></pre>\n' });
        continue;
      }
      if (line.includes('|') && i + 1 < lines.length && RE.tableSep.test(lines[i + 1]) && lines[i + 1].includes('-')) {
        const head = splitRow(line), seps = splitRow(lines[i + 1]);
        if (head.length === seps.length) {
          const align = seps.map(c => c.startsWith(':') && c.endsWith(':') ? 'center' : c.endsWith(':') ? 'right' : c.startsWith(':') ? 'left' : '');
          const cell = (tag, txt, k) => '<' + tag + (align[k] ? ' align="' + align[k] + '"' : '') + '>' + ctx.inline(txt.replace(/\\\|/g, '|')) + '</' + tag + '>\n';
          let html = '<table>\n<thead>\n<tr>\n' + head.map((c, k) => cell('th', c, k)).join('') + '</tr>\n</thead>\n';
          i += 2;
          const body = [];
          while (i < lines.length && !blank(lines[i]) && !startsBlock(lines[i])) {
            const cells = splitRow(lines[i]);
            body.push('<tr>\n' + head.map((_, k) => cell('td', cells[k] || '', k)).join('') + '</tr>\n'); i++;
          }
          if (body.length) html += '<tbody>\n' + body.join('') + '</tbody>\n';
          out.push({ type: 'table', html: html + '</table>\n' });
          continue;
        }
      }
      // paragraph (maybe a setext heading)
      const para = [line.replace(/^[ \t]+/, '')]; i++;
      let setext = 0;
      while (i < lines.length && !blank(lines[i])) {
        if (RE.setext1.test(lines[i])) { setext = 1; i++; break; }
        if (RE.setext2.test(lines[i])) { setext = 2; i++; break; }
        if (startsBlock(lines[i])) break;
        if (lines[i].includes('|') && i + 1 < lines.length && RE.tableSep.test(lines[i + 1])) break;
        para.push(lines[i].replace(/^[ \t]+/, '')); i++;
      }
      const text = para.join('\n').replace(/[ \t]+$/, '');
      if (setext) { ctx.headings.push({ level: setext, inner: ctx.inline(text) }); out.push({ type: 'h', heading: ctx.headings[ctx.headings.length - 1] }); }
      else out.push({ type: 'p', inner: ctx.inline(text) });
    }
    return out;
  }

  function parseList(lines, i, ctx) {
    const first = RE.item.exec(lines[i]);
    const ordered = /\d/.test(first[2]);
    const kind = ordered ? first[2].slice(-1) : first[2];
    const start = ordered ? parseInt(first[2], 10) : 1;
    const items = [];
    let loose = false;
    while (i < lines.length) {
      const m = RE.item.exec(lines[i]);
      if (!m || (/\d/.test(m[2]) ? m[2].slice(-1) : m[2]) !== kind || /\d/.test(m[2]) !== ordered) break;
      const spaces = m[3].replace(/\t/g, '    ').length;
      const offset = m[1].length + m[2].length + (m[4] === '' ? 1 : spaces > 4 ? 1 : spaces);
      const content = [m[4] === '' ? '' : (spaces > 4 ? ' '.repeat(spaces - 1) : '') + m[4]];
      i++;
      let sawBlank = false;
      while (i < lines.length) {
        const l = lines[i];
        if (blank(l)) { content.push(''); sawBlank = true; i++; continue; }
        const ind = /^ */.exec(l.replace(/^\t/, '    '))[0].length;
        if (ind >= offset) { content.push(l.replace(/^\t/, '    ').slice(offset)); if (sawBlank) loose = true; sawBlank = false; i++; continue; }
        if (!sawBlank && !startsBlock(l) && !RE.item.test(l) && content.some(c => !blank(c))) { content.push(l.trim()); i++; continue; } // lazy continuation
        break;
      }
      while (content.length && blank(content[content.length - 1])) content.pop();
      items.push(content);
      if (sawBlank && i < lines.length && RE.item.test(lines[i])) {
        const n = RE.item.exec(lines[i]);
        if ((/\d/.test(n[2]) ? n[2].slice(-1) : n[2]) === kind && n[1].length < offset) loose = true;
      }
      if (i < lines.length && blank(lines[i - 1] || 'x') && !RE.item.test(lines[i])) break;
    }
    const lis = items.map(content => {
      let task = '';
      const t = /^\[([ xX])\][ \t]+/.exec(content[0] || '');
      if (t) { task = '<input type="checkbox" disabled=""' + (t[1] !== ' ' ? ' checked=""' : '') + ' /> '; content[0] = content[0].slice(t[0].length); ctx.stats.tasks++; }
      const blocks = parseBlocks(content, Object.assign({}, ctx, { tight: !loose }));
      if (!blocks.length) return '<li>' + task.trim() + '</li>\n';
      if (!loose && blocks[0].type === 'p') {
        const rest = render(blocks.slice(1), true);
        return '<li>' + task + blocks[0].inner + (rest ? '\n' + rest : '') + '</li>\n';
      }
      return '<li>' + task + '\n' + render(blocks, !loose) + '</li>\n';
    });
    const tag = ordered ? 'ol' : 'ul';
    return { block: { type: 'list', html: '<' + tag + (ordered && start !== 1 ? ' start="' + start + '"' : '') + '>\n' + lis.join('') + '</' + tag + '>\n' }, next: i };
  }

  function render(blocks, tight) {
    return blocks.map(b => {
      if (b.type === 'p') return tight ? b.inner + '\n' : '<p>' + b.inner + '</p>\n';
      if (b.type === 'h') { const h = b.heading; return '<h' + h.level + (h.id ? ' id="' + h.id + '"' : '') + '>' + h.inner + '</h' + h.level + '>\n'; }
      return b.html;
    }).join('');
  }

  function headingSlug(html) {
    return html.replace(/<[^>]+>/g, '').replace(/&[a-z#0-9]+;/gi, '').toLowerCase().trim().replace(/[^\p{L}\p{N}\s-]/gu, '').replace(/\s/g, '-');
  }

  /** Markdown → { html, headings, stats } */
  function toHtml(md, opts) {
    const o = opts || {};
    const stats = { links: 0, images: 0, blocked: 0, tasks: 0 };
    let src = String(md).replace(/\r\n?/g, '\n').replace(/\u0000/g, '�');
    src = src.split('\n').map(l => l.replace(/^\t+/, t => '    '.repeat(t.length))).join('\n');
    const refs = new Map();
    let inFence = false;
    const lines = src.split('\n').filter(l => {
      if (RE.fence.test(l)) inFence = !inFence;
      if (inFence) return true;
      const m = /^ {0,3}\[([^\]]+)\]:[ \t]*<?(\S+?)>?(?:[ \t]+(?:"([^"]*)"|'([^']*)'|\(([^)]*)\)))?[ \t]*$/.exec(l);
      if (!m) return true;
      const key = m[1].trim().toLowerCase().replace(/\s+/g, ' ');
      if (!refs.has(key)) refs.set(key, { url: m[2], title: m[3] || m[4] || m[5] || '' });
      return false;
    });
    const headings = [];
    const ctx = { inline: makeInline(refs, stats), headings, stats, tight: false };
    const blocks = parseBlocks(lines, ctx);
    if (o.ids) {
      const used = new Map();
      for (const h of headings) {
        const base = headingSlug(h.inner) || 'section';
        const n = used.get(base) || 0;
        used.set(base, n + 1);
        h.id = n ? base + '-' + n : base;
      }
    }
    return { html: render(blocks, false), headings, stats };
  }

  /** Plain-text reading view: bullets and numbers for lists, underlined headings, | between table cells. */
  function toPlainText(html) {
    const decode = t => t.replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&#(\d+);/g, (m, n) => String.fromCodePoint(+n))
      .replace(/&#x([0-9a-f]+);/gi, (m, n) => String.fromCodePoint(parseInt(n, 16))).replace(/&copy;/g, '©').replace(/&nbsp;/g, ' ').replace(/&amp;/g, '&');
    let headStart = -1, inPre = false;
    const lists = [], links = [], quotes = [];
    // The text is built as a list of pieces so long documents stay fast: looking at or trimming the
    // end of one growing string would copy the whole text again for every list item.
    const parts = [];
    const add = t => { if (t) parts.push(t); };
    const mark = () => parts.length;
    const since = i => parts.slice(i).join('');
    const nlCount = () => {
      let n = 0;
      for (let k = parts.length - 1; k >= 0; k--) { const t = parts[k]; let j = t.length - 1; while (j >= 0 && t[j] === '\n') { n++; j--; } if (j >= 0) break; }
      return n;
    };
    const endWith = nl => {
      while (parts.length) { const t = parts[parts.length - 1].replace(/\n+$/, ''); if (t) { parts[parts.length - 1] = t; break; } parts.pop(); }
      add(nl);
    };
    for (const part of html.split(/(<[^>]+>)/)) {
      if (!part) continue;
      if (part[0] !== '<') { if (!inPre && !part.trim()) continue; if (!inPre && lists.length && nlCount() > 0) add('   '.repeat(lists.length)); add(decode(inPre ? part : part.replace(/\n+$/, '').replace(/\n/g, lists.length ? '\n' + '   '.repeat(lists.length) : '\n'))); continue; }
      const tag = /^<\/?([a-z0-9]+)/i.exec(part)[1].toLowerCase(), close = part[1] === '/';
      if (tag === 'ul' || tag === 'ol') {
        if (close) { lists.pop(); if (!lists.length) endWith('\n\n'); }
        else { const st = /start="(\d+)"/.exec(part); lists.push({ ordered: tag === 'ol', n: st ? +st[1] : 1 }); }
      } else if (tag === 'li' && !close) {
        const l = lists[lists.length - 1];
        if (nlCount() < 2) endWith('\n');
        add('   '.repeat(lists.length - 1) + (l && l.ordered ? (l.n++) + '. ' : '• '));
      } else if (tag === 'input') add(/checked/.test(part) ? '[x]' : '[ ]');
      else if (tag === 'a') {
        if (!close) { const hr = /href="([^"]*)"/.exec(part); links.push({ href: hr ? decode(hr[1]) : '', start: mark() }); }
        else {
          const l = links.pop();
          const shown = l ? since(l.start).trim() : '';
          if (l && l.href && l.href !== '#' && shown !== l.href && 'mailto:' + shown !== l.href && 'http://' + shown !== l.href) add(' (' + l.href + ')');
        }
      } else if (tag === 'img') {
        const alt = /alt="([^"]*)"/.exec(part);
        add('[image' + (alt && alt[1] ? ': ' + decode(alt[1]) : '') + ']');
      } else if (tag === 'blockquote') {
        if (!close) quotes.push(mark());
        else {
          const body = parts.splice(quotes.pop()).join('').replace(/\n+$/, '');
          add(body.split('\n').map(l => (l.trim() ? l.replace(/^( *)/, '$1> ') : '>')).join('\n') + '\n\n');
        }
      }
      else if (/^h[1-6]$/.test(tag)) {
        if (!close) headStart = mark();
        else { const t = since(headStart); add(tag === 'h1' || tag === 'h2' ? '\n' + (tag === 'h1' ? '=' : '-').repeat(Math.max(3, [...t].length)) : ''); add('\n\n'); }
      } else if (tag === 'br') add('\n' + '   '.repeat(lists.length));
      else if (tag === 'hr') add('———\n\n');
      else if (tag === 'pre') { inPre = !close; if (close) endWith('\n\n'); }
      else if ((tag === 'p' || tag === 'table') && close) endWith(lists.length ? '\n' : '\n\n');
      else if ((tag === 'td' || tag === 'th') && close) add(' | ');
      else if (tag === 'tr' && close) { if (parts[parts.length - 1] === ' | ') parts.pop(); add('\n'); }
    }
    const out = parts.join('');
    return out.replace(/[ \t]+\n/g, '\n').replace(/\n{3,}/g, '\n\n').trim() + '\n';
  }

  const spec = {
    inputs: [
      { id: 'md', label: 'Markdown', type: 'textarea', rows: 12, wide: true,
        value: '# Trip to Hunza\n\nPacking list for **3 days**, budget *Rs 45,000*.\n\n## To do\n\n- [x] Book the bus to Gilgit\n- [ ] Exchange cash\n- Pack:\n  1. Warm jacket\n  2. Power bank\n\n> Check the KKH road status before leaving.\n\n| Day | Plan |\n| :-- | :-- |\n| 1 | Karimabad |\n| 2 | Attabad Lake |\n\nSee [the weather](https://example.com/weather "Forecast") or `call 1122` in an emergency.' },
      { id: 'output', label: 'Show', type: 'select', value: 'html', options: [{ value: 'html', label: 'HTML snippet' }, { value: 'page', label: 'Full HTML page' }, { value: 'text', label: 'Reading view (plain text)' }] },
      { id: 'ids', label: 'Add anchor ids to headings (like GitHub)', type: 'checkbox', value: true }
    ],
    compute(v) {
      const md = String(v.md === undefined ? '' : v.md);
      if (!md.trim()) L.fail('Write or paste some Markdown.');
      if (md.length > 2000000) L.fail('The text is too long (over 2,000,000 characters).');
      if (!['html', 'page', 'text'].includes(v.output)) L.fail('Choose what to show.');
      const r = toHtml(md, { ids: !!v.ids });
      // Count the words a reader sees: not URLs, link titles, Markdown syntax or code blocks.
      const seen = r.html.replace(/<pre>[\s\S]*?<\/pre>/g, ' ').replace(/<[^>]+>/g, ' ').replace(/&(?:[a-z]+|#\d+|#x[0-9a-f]+);/gi, ' ');
      const words = (seen.match(/[\p{L}\p{N}]+(?:[.,'’][\p{L}\p{N}]+)*/gu) || []).length;
      const title = r.headings.length ? r.headings[0].inner.replace(/<[^>]+>/g, '') : 'Document';
      let text = r.html, filename = 'snippet.html';
      if (v.output === 'page') { text = '<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n<title>' + title + '</title>\n<style>body{font-family:system-ui,sans-serif;max-width:46rem;margin:2rem auto;padding:0 1rem;line-height:1.6}pre{background:#f4f4f4;padding:1rem;overflow:auto}table{border-collapse:collapse}th,td{border:1px solid #ccc;padding:.3rem .6rem}blockquote{border-left:4px solid #ccc;margin:0;padding-left:1rem;color:#555}</style>\n</head>\n<body>\n' + r.html + '</body>\n</html>\n'; filename = 'page.html'; }
      if (v.output === 'text') { text = toPlainText(r.html); filename = 'reading-view.txt'; }
      return {
        items: [{ label: 'Words', value: String(words) }, { label: 'Reading time', value: Math.max(1, Math.round(words / 200)) + ' min' }, { label: 'Headings', value: String(r.headings.length) },
          { label: 'Links / images', value: r.stats.links + ' / ' + r.stats.images + (r.stats.blocked ? ` (${r.stats.blocked} unsafe link${r.stats.blocked > 1 ? 's' : ''} disabled)` : '') }],
        text, filename, mime: v.output === 'text' ? 'text/plain' : 'text/html',
        table: r.headings.length ? { caption: 'Outline', columns: ['Level', 'Heading', 'Anchor'], rows: r.headings.map(h => ['H' + h.level, '  '.repeat(h.level - 1) + h.inner.replace(/<[^>]+>/g, ''), h.id ? '#' + h.id : '—']) } : undefined,
        note: 'This page shows the HTML your Markdown becomes (or a plain-text reading view); open the downloaded page in a browser to see it styled. Raw HTML typed into the Markdown is shown as text, for safety.'
      };
    }
  };
  return { meta, spec, toHtml, toPlainText };
});
