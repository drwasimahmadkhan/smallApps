(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'env-file-validator', name: 'Env File Validator', tagline: 'Find duplicate or malformed keys in a .env file',
    features: ['Duplicate keys, with the line of each copy', 'Malformed lines: no =, bad key names, unclosed quotes', 'Warnings for spaces around =, unquoted spaces, empty and placeholder values', 'Missing keys compared with your .env.example', 'A cleaned copy with duplicates removed; values never appear in the report']
  };

  const KEY_RE = /^[A-Za-z_][A-Za-z0-9_]*$/;
  const PLACEHOLDER = /^(changeme|change_me|change-me|todo|tbd|xxx+|your[_-]?.*|<.*>|\.\.\.|replace[_-]?me|placeholder|secret|password|example)$/i;
  const SEV_ORDER = { Error: 0, Warning: 1, Note: 2 };

  /**
   * Parse .env text the way dotenv-style loaders read it.
   * Returns { entries: [{key, line, endLine, value, raw}], issues: [{line, key, severity, problem}], out: [lines for the cleaned copy] }.
   */
  function parse(text) {
    const lines = L.lines(String(text || '').replace(/^﻿/, ''));
    const entries = [], issues = [];
    const add = (line, key, severity, problem) => issues.push({ line, key, severity, problem });
    const kept = []; // { kind: 'raw', text } | { kind: 'entry', idx }
    for (let i = 0; i < lines.length; i++) {
      const raw = lines[i];
      const ln = i + 1;
      const t = raw.trim();
      if (t === '' || t.startsWith('#')) { kept.push({ kind: 'raw', text: raw }); continue; }
      const body = t.replace(/^export\s+/, '');
      const eq = body.indexOf('=');
      if (eq < 0) { add(ln, body.split(/\s/)[0].slice(0, 40), 'Error', 'No = sign: write it as KEY=value'); kept.push({ kind: 'raw', text: '# FIXME ' + raw }); continue; }
      const keyPart = body.slice(0, eq);
      const key = keyPart.trim();
      let rest = body.slice(eq + 1);
      if (!key) { add(ln, '', 'Error', 'The line starts with = and has no key'); kept.push({ kind: 'raw', text: '# FIXME ' + raw }); continue; }
      if (!KEY_RE.test(key)) {
        const why = /^\d/.test(key) ? 'starts with a digit' : /\s/.test(key) ? 'contains a space' : 'has characters other than letters, digits and _';
        add(ln, key.slice(0, 40), 'Error', `Bad key name: it ${why}`);
        kept.push({ kind: 'raw', text: '# FIXME ' + raw }); continue;
      }
      const spaced = keyPart !== keyPart.trimEnd() || /^\s/.test(rest);
      if (spaced) add(ln, key, 'Warning', 'Spaces around = break the file when a shell or Docker reads it');
      rest = rest.replace(/^\s+/, '');
      let value, endLine = ln, quoted = false;
      const q = rest[0];
      if (q === '"' || q === "'" || q === '`') {
        quoted = true;
        let buf = rest.slice(1), j = i, close = -1;
        const findClose = s => { for (let k = 0; k < s.length; k++) { if (s[k] === '\\' && q === '"') { k++; continue; } if (s[k] === q) return k; } return -1; };
        close = findClose(buf);
        let collected = buf;
        while (close < 0 && j + 1 < lines.length) { j++; collected += '\n' + lines[j]; close = findClose(collected); }
        if (close < 0) {
          add(ln, key, 'Error', `The ${q === '"' ? 'double' : q === "'" ? 'single' : 'back'} quote is never closed`);
          kept.push({ kind: 'raw', text: '# FIXME ' + raw });
          continue;
        }
        value = collected.slice(0, close);
        const after = collected.slice(close + 1);
        if (after.trim() && !/^\s+#/.test(after)) add(j + 1, key, 'Warning', 'Text after the closing quote is ignored by most loaders');
        endLine = j + 1;
        i = j;
      } else {
        const hash = rest.search(/\s#/);
        value = (hash >= 0 ? rest.slice(0, hash) : rest);
        if (/\s+$/.test(value) && hash < 0) add(ln, key, 'Warning', 'Trailing spaces after the value (some loaders keep them)');
        value = value.trim();
        if (/\s/.test(value)) add(ln, key, 'Warning', 'The value has spaces but no quotes; quote it for shells and Docker');
        if (/^["'`]|["'`]$/.test(value)) add(ln, key, 'Warning', 'Quote at only one end of the value');
      }
      if (value === '') add(ln, key, 'Note', 'Empty value');
      else if (PLACEHOLDER.test(value)) add(ln, key, 'Warning', 'The value looks like a placeholder; fill in the real one');
      if (key !== key.toUpperCase()) add(ln, key, 'Note', 'Not in upper case (the usual convention)');
      const rawText = lines.slice(ln - 1, endLine).join('\n');
      entries.push({ key, line: ln, endLine, value, quoted, raw: spaced ? rawText.replace(/^(\s*(?:export\s+)?)([A-Za-z_][A-Za-z0-9_]*)\s*=\s*/, '$1$2=') : rawText });
      kept.push({ kind: 'entry', idx: entries.length - 1 });
    }
    // duplicates: the last definition usually wins (dotenv, python-dotenv, Docker)
    const byKey = new Map();
    entries.forEach((e, idx) => { if (!byKey.has(e.key)) byKey.set(e.key, []); byKey.get(e.key).push(idx); });
    const dropped = new Set();
    for (const [key, list] of byKey) {
      if (list.length < 2) continue;
      const lastE = entries[list[list.length - 1]];
      for (const idx of list.slice(0, -1)) {
        const e = entries[idx];
        dropped.add(idx);
        add(e.line, key, 'Error', `Duplicate: defined again on line ${lastE.line}${e.value === lastE.value ? ' with the same value' : ' with a different value'} (the last one usually wins)`);
      }
    }
    const out = kept.filter(k => k.kind === 'raw' || !dropped.has(k.idx)).map(k => (k.kind === 'raw' ? k.text : entries[k.idx].raw));
    return { entries, issues, byKey, out, dropped };
  }

  /** Keys from a .env.example or a plain list (one per line, or comma separated). */
  function requiredKeys(text) {
    const keys = [];
    for (const raw of L.lines(text)) {
      const t = raw.trim();
      if (!t || t.startsWith('#')) continue;
      for (const part of (t.includes('=') ? [t.replace(/^export\s+/, '').split('=')[0]] : t.split(','))) {
        const k = part.trim();
        if (!k) continue;
        if (!KEY_RE.test(k)) L.fail(`"${k.slice(0, 40)}" in the required keys is not a valid key name.`);
        if (!keys.includes(k)) keys.push(k);
      }
    }
    return keys;
  }

  const SAMPLE = ['# App settings', 'APP_NAME=Dukaan', 'PORT = 3000', 'DATABASE_URL="postgres://user:pass@localhost:5432/shop"', 'API_KEY=changeme', 'PORT=8080', '2FA_SECRET=abc', 'SMTP HOST=mail.example.com', 'WELCOME_TEXT=Hello there', 'DEBUG='].join('\n');

  const spec = {
    inputs: [
      { id: 'env', label: '.env file', type: 'textarea', rows: 12, wide: true, value: SAMPLE, help: 'Checked in your browser only. Values are never shown in the report.' },
      { id: 'required', label: 'Required keys or your .env.example (optional)', type: 'textarea', rows: 5, value: 'APP_NAME\nPORT\nDATABASE_URL\nAPI_KEY\nREDIS_URL' },
      { id: 'extra', label: 'Also list keys that are not in the required list', type: 'checkbox', value: false },
      { id: 'notes', label: 'Show notes (empty values, lower-case keys)', type: 'checkbox', value: true }
    ],
    compute(v) {
      const text = String(v.env === undefined || v.env === null ? '' : v.env);
      if (!text.trim()) L.fail('Paste the contents of your .env file.');
      if (text.length > 2000000) L.fail('The file is too long to check here (over 2 MB).');
      const p = parse(text);
      const req = requiredKeys(v.required);
      const missing = req.filter(k => !p.byKey.has(k));
      for (const k of missing) p.issues.push({ line: 0, key: k, severity: 'Error', problem: 'Missing: it is in the required list but not in the file' });
      if (v.extra && req.length) for (const [k, list] of p.byKey) if (!req.includes(k)) p.issues.push({ line: p.entries[list[0]].line, key: k, severity: 'Note', problem: 'Not in the required list (maybe unused or misspelt)' });
      const shown = p.issues.filter(x => v.notes !== false || x.severity !== 'Note').sort((a, b) => (a.line || 1e9) - (b.line || 1e9) || SEV_ORDER[a.severity] - SEV_ORDER[b.severity]);
      const count = s => p.issues.filter(x => x.severity === s).length;
      const dups = [...p.byKey.values()].filter(l => l.length > 1).length;
      const errors = count('Error');
      return {
        items: [
          { label: 'Result', value: errors ? `${errors} error${errors === 1 ? '' : 's'} to fix` : count('Warning') ? 'No errors, but check the warnings' : 'Looks good' },
          { label: 'Variables', value: `${p.byKey.size} key${p.byKey.size === 1 ? '' : 's'} on ${p.entries.length} line${p.entries.length === 1 ? '' : 's'}` },
          { label: 'Duplicate keys', value: dups ? [...p.byKey].filter(([, l]) => l.length > 1).map(([k, l]) => `${k} (lines ${l.map(i => p.entries[i].line).join(', ')})`).join('; ') : 'none' },
          { label: 'Missing required keys', value: req.length ? (missing.length ? missing.join(', ') : 'none') : 'no required list given' },
          { label: 'Warnings', value: String(count('Warning')) }
        ],
        table: shown.length ? { caption: 'Problems by line (values are hidden)', columns: ['Line', 'Key', 'Level', 'Problem'], rows: shown.map(x => [x.line ? String(x.line) : '—', x.key, x.severity, x.problem]) } : undefined,
        text: p.out.join('\n'),
        filename: '.env',
        note: 'The text below is a cleaned copy: earlier duplicates removed (the last value kept), spaces around = removed, and broken lines commented out with # FIXME. It contains your values, so do not share it.'
      };
    }
  };
  return { meta, spec, parse, requiredKeys };
});
