(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'snippet-manager',
    name: 'Snippet Manager',
    tagline: 'Save and search reusable code snippets in the browser',
    features: ['One library of snippets, saved in this browser as you type: start each with a line like ### Title [language] #tag',
      'Search titles, tags and code; #tag matches a tag exactly; filter by language',
      'Open a snippet by number to copy just its code, indentation kept exactly',
      'Download the library as Markdown, or as a VS Code snippets file (with $ escaped so it is not read as a placeholder)',
      'Titles used twice and snippets with no code are pointed out']
  };
  const MAX_CHARS = 500000;
  const HEADER = /^###\s*(.*)$/;
  const str = x => String(x === undefined || x === null ? '' : x);

  /** Reads "### Title [lang] #tag #tag" headers and the code under each. */
  function parseLibrary(text) {
    const out = [];
    let cur = null;
    str(text).replace(/\r\n?/g, '\n').split('\n').forEach((line, i) => {
      const m = HEADER.exec(line);
      if (m) {
        let rest = m[1];
        const tags = [];
        rest = rest.replace(/(^|\s)#([\w.+-]+)/g, (_, sp, t) => { tags.push(t.toLowerCase()); return ''; });
        let lang = '';
        rest = rest.replace(/\[([^\]]*)\]/, (_, l) => { lang = l.trim().toLowerCase(); return ''; });
        const title = rest.replace(/\s+/g, ' ').trim();
        if (!title) L.fail(`Line ${i + 1}: give the snippet a title after ###.`);
        if (title.length > 120) L.fail(`Line ${i + 1}: keep the title under 120 characters.`);
        cur = { title, lang, tags: [...new Set(tags)], lines: [], line: i + 1 };
        out.push(cur);
        return;
      }
      if (!cur) { if (line.trim()) L.fail(`Line ${i + 1}: start the library with a title line like ### My snippet [js] #tag`); return; }
      cur.lines.push(line);
    });
    for (const s of out) {
      while (s.lines.length && !s.lines[s.lines.length - 1].trim()) s.lines.pop(); // blank lines before the next title
      while (s.lines.length && !s.lines[0].trim()) s.lines.shift();
      s.code = s.lines.join('\n');
    }
    return out.map((s, i) => Object.assign(s, { n: i + 1 }));
  }

  function matches(s, terms, lang) {
    if (lang && s.lang !== lang) return false;
    const hay = (s.title + '\n' + s.code).toLowerCase();
    return terms.every(t => (t.startsWith('#') && t.length > 1 ? s.tags.includes(t.slice(1)) : hay.includes(t) || s.tags.some(g => g.includes(t))));
  }

  const slug = t => t.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'snippet';
  /** VS Code user snippets: $ is escaped (\$) so the code is pasted as written, not as placeholders. */
  function vscodeJson(list) {
    const o = {};
    for (const s of list) {
      let key = s.title, k = 2;
      while (L.hasOwn(o, key)) key = `${s.title} (${k++})`;
      o[key] = { prefix: slug(s.title), body: s.lines.map(l => l.replace(/\$/g, '\\$')), description: [s.lang, ...s.tags.map(t => '#' + t)].filter(Boolean).join(' ') };
    }
    return JSON.stringify(o, null, 2) + '\n';
  }

  const spec = {
    inputs: [
      { id: 'library', label: 'Snippet library (### Title [language] #tags, then the code)', type: 'textarea', rows: 16, wide: true,
        value: "### Git: undo last commit, keep changes [bash] #git\ngit reset --soft HEAD~1\n\n### Format rupees [js] #money #format\nconst rs = n => 'Rs. ' + n.toLocaleString('en-PK');\n\n### Read a CSV file [python] #csv #files\nimport csv\nwith open('data.csv', newline='') as f:\n    for row in csv.reader(f):\n        print(row)\n" },
      { id: 'search', label: 'Search (words, or #tag)', type: 'text', value: '' },
      { id: 'lang', label: 'Only this language (optional)', type: 'text', value: '', placeholder: 'python' },
      { id: 'open', label: 'Open snippet number (copy just its code)', type: 'number', value: '' },
      { id: 'export', label: 'Download as', type: 'select', value: 'markdown', options: [{ value: 'markdown', label: 'Markdown (the library as written)' }, { value: 'vscode', label: 'VS Code snippets (.code-snippets)' }] }
    ],
    compute(v) {
      const text = str(v.library);
      if (text.length > MAX_CHARS) L.fail('The library is over 500,000 characters: download it and split it, so the browser can keep saving it.');
      const exp = str(v.export);
      L.choice({ markdown: 1, vscode: 1 }, exp, 'download format');
      const all = parseLibrary(text);
      const note = 'Saved in this browser only, as you type. Do not keep passwords or API keys here: it is stored unencrypted.';
      if (!all.length) return { items: [{ label: 'Snippets', value: 'None yet: start with a line like ### My snippet [js] #tag' }], note };
      const oRaw = str(v.open).trim();
      const open = oRaw ? L.num(oRaw, 'The snippet number', { min: 1, max: all.length, integer: true }) : null;
      const terms = str(v.search).toLowerCase().split(/\s+/).filter(Boolean);
      const lang = str(v.lang).trim().toLowerCase();
      const shown = all.filter(s => matches(s, terms, lang));
      const langs = [...new Set(all.map(s => s.lang).filter(Boolean))].sort();
      const seen = new Map(), dup = [];
      for (const s of all) { const k = s.title.toLowerCase(); if (seen.has(k)) dup.push(`"${s.title}" (snippets ${seen.get(k)} and ${s.n})`); else seen.set(k, s.n); }
      const empty = all.filter(s => !s.code.trim()).map(s => s.n);
      const items = [
        { label: 'Snippets', value: terms.length || lang ? `${shown.length} shown of ${all.length}` : String(all.length) },
        { label: 'Languages', value: langs.length ? langs.join(', ') : 'none given' },
        { label: 'Tags', value: [...new Set(all.flatMap(s => s.tags))].sort().map(t => '#' + t).join(' ') || 'none' }
      ];
      if (dup.length) items.push({ label: 'Same title twice', value: dup.join('; ') });
      if (empty.length) items.push({ label: 'No code yet', value: 'snippet ' + empty.join(', ') });
      let out, filename, mime;
      if (open) {
        const s = all[open - 1];
        items.unshift({ label: `Open: ${s.n}. ${s.title}`, value: `${s.lines.length} line${s.lines.length === 1 ? '' : 's'}${s.lang ? ' of ' + s.lang : ''}`, highlight: true });
        out = s.code; filename = `${slug(s.title)}.txt`; mime = 'text/plain';
      } else if (exp === 'vscode') {
        out = vscodeJson(shown); filename = 'my-snippets.code-snippets'; mime = 'application/json';
      } else {
        out = shown.map(s => `### ${s.title}${s.lang ? ` [${s.lang}]` : ''}${s.tags.map(t => ' #' + t).join('')}\n${s.code}`).join('\n\n') + '\n';
        filename = 'snippets.md'; mime = 'text/markdown';
      }
      return Object.assign({ items, text: out, filename, mime, note },
        shown.length ? { table: { caption: 'Snippets', columns: ['#', 'Title', 'Language', 'Tags', 'Lines'], rows: shown.map(s => [s.n, s.title, s.lang || '—', s.tags.map(t => '#' + t).join(' '), s.lines.length]) } } : {});
    }
  };
  return { meta, spec, parseLibrary, vscodeJson, matches };
});
