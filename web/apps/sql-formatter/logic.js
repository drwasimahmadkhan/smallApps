(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'sql-formatter', name: 'SQL Formatter', tagline: 'Format SQL queries for readability',
    features: ['Each clause on its own line, lists and AND/OR conditions one per line', 'Subqueries and CASE expressions indented', 'Keywords in UPPER or lower case, or left as typed', 'Strings, quoted names and comments never changed', 'Points to unclosed quotes, comments and brackets'] };

  const KEYWORDS = new Set(('select from where and or not in is null as on join inner left right full outer cross natural group by order having limit offset fetch first next rows only union all intersect except minus distinct ' +
    'insert into values update set delete create table alter drop truncate index view primary key foreign references default unique check constraint add column rename to ' +
    'case when then else end between like ilike exists asc desc nulls last with recursive returning true false over partition window qualify using conflict do nothing ' +
    'count sum avg min max coalesce nullif cast extract interval date time timestamp if replace begin commit rollback transaction grant revoke any some lateral top escape').split(' '));
  // Phrases that start a clause. Longest first so "LEFT OUTER JOIN" wins over "LEFT".
  const PHRASES = [
    ['block', 'SELECT DISTINCT'], ['block', 'SELECT'], ['block', 'FROM'], ['block', 'WHERE'], ['block', 'GROUP BY'], ['block', 'ORDER BY'], ['block', 'HAVING'], ['block', 'WINDOW'], ['block', 'QUALIFY'],
    ['block', 'VALUES'], ['block', 'SET'], ['block', 'RETURNING'], ['block', 'WITH RECURSIVE'], ['block', 'WITH'], ['block', 'UPDATE'], ['block', 'DELETE FROM'], ['block', 'INSERT INTO'],
    ['setop', 'UNION ALL'], ['setop', 'UNION'], ['setop', 'INTERSECT'], ['setop', 'EXCEPT'], ['setop', 'MINUS'],
    ['line', 'LIMIT'], ['line', 'OFFSET'], ['line', 'FETCH'], ['line', 'ON CONFLICT'], ['line', 'FOR UPDATE'], ['line', 'FOR SHARE'],
    ['join', 'LEFT OUTER JOIN'], ['join', 'RIGHT OUTER JOIN'], ['join', 'FULL OUTER JOIN'], ['join', 'INNER JOIN'], ['join', 'LEFT JOIN'], ['join', 'RIGHT JOIN'], ['join', 'FULL JOIN'],
    ['join', 'CROSS JOIN'], ['join', 'NATURAL JOIN'], ['join', 'JOIN']
  ].map(([kind, p]) => ({ kind, words: p.split(' ') }));

  // Operators of two or more characters, longest first. A space inside one of them would break the query.
  const OPS = ['->>', '#>>', '<=>', '<->', '<#>', '!~*', '~~*', '!~~', '<=', '>=', '<>', '!=', '||', '::', '->', ':=', '==', '=>', '<<', '>>', '!~', '~*', '~~', '&&', '@>', '<@', '@@', '#>', '#-', '?|', '?&',
    '+=', '-=', '*=', '/=', '%=', '&=', '|=', '^='];
  function operatorAt(s, i) {
    const op = OPS.find(o => s.startsWith(o, i));
    const next = op && s[i + op.length] || '';
    if (/@$/.test(op || '') && /[\p{L}_@]/u.test(next)) return ''; // x<@name and @@name are T-SQL variables
    if (op === '?|' && next === '|') return '';                    // ?||'x' joins text to a placeholder
    return op || '';
  }

  /** Split SQL into tokens, keeping strings, quoted names and comments whole. */
  function tokenize(sql, backslash) {
    const s = String(sql), out = [];
    let i = 0, space = false;
    const lineAt = at => s.slice(0, at).split('\n').length;
    const closeQuote = (q, st, what) => {
      let j = st + 1;
      for (;;) {
        const k = s.indexOf(q, j);
        if (k < 0) L.fail(`Line ${lineAt(st)}: this ${what} is never closed with ${q}.` + (q === "'" ? " A quote inside text is written twice: 'it''s'." : ''));
        if (q !== ']' && s[k + 1] === q) { j = k + 2; continue; }     // doubled quote = escaped
        if (q === "'" && (backslash || /[eE]$/.test(s.slice(Math.max(0, st - 1), st)))) {
          let n = 0; for (let b = k - 1; b > st && s[b] === '\\'; b--) n++;
          if (n % 2 === 1) { j = k + 1; continue; }   // \' is an escaped quote (E'...' strings, MySQL)
        }
        if (q === '"' && backslash) {
          let n = 0; for (let b = k - 1; b > st && s[b] === '\\'; b--) n++;
          if (n % 2 === 1) { j = k + 1; continue; }
        }
        return k + 1;
      }
    };
    while (i < s.length) {
      const c = s[i], c2 = s.slice(i, i + 2);
      let end, type;
      if (/\s/.test(c)) { while (i < s.length && /\s/.test(s[i])) i++; space = true; continue; }
      if (c2 === '--' || c === '#' && /^#\s/.test(s.slice(i, i + 2))) { end = s.indexOf('\n', i); if (end < 0) end = s.length; type = 'lcomment'; }
      else if (c2 === '/*') { end = s.indexOf('*/', i + 2); if (end < 0) L.fail(`Line ${lineAt(i)}: this /* comment is never closed with */.`); end += 2; type = 'bcomment'; }
      else if (c === '$' && /^\$([A-Za-z_]\w*)?\$/.test(s.slice(i))) {
        const tag = /^\$([A-Za-z_]\w*)?\$/.exec(s.slice(i))[0];
        end = s.indexOf(tag, i + tag.length);
        if (end < 0) L.fail(`Line ${lineAt(i)}: this ${tag} quoted text is never closed with ${tag}.`);
        end += tag.length; type = 'string';
      }
      else if (c === "'") { end = closeQuote("'", i, 'text in quotes'); type = 'string'; }
      else if (c === '"') { end = closeQuote('"', i, 'quoted name'); type = 'ident'; }
      else if (c === '`') { end = closeQuote('`', i, 'quoted name'); type = 'ident'; }
      else if (c === '[' ) { end = closeQuote(']', i, 'bracketed name'); type = 'ident'; }
      else if (/[0-9]/.test(c) || (c === '.' && /[0-9]/.test(s[i + 1] || ''))) { const m = /^(0x[0-9a-f]+|(\d+\.?\d*|\.\d+)(e[-+]?\d+)?)/i.exec(s.slice(i)); end = i + m[0].length; type = 'number'; }
      else if (/^[eEnNxXbB]'/.test(s.slice(i, i + 2))) { end = closeQuote("'", i + 1, 'text in quotes'); type = 'string'; }   // E'..', N'..', X'..', B'..' prefixes stay attached
      else if (operatorAt(s, i)) { end = i + operatorAt(s, i).length; type = 'op'; }
      else if (/[\p{L}_@$#]/u.test(c) || (c === ':' && /[\p{L}_]/u.test(s[i + 1] || ''))) { let j = i + 1; while (j < s.length && /[\p{L}\p{N}_$#@]/u.test(s[j])) j++; end = j; type = 'word'; }
      else if (c === '?') { end = i + 1; type = 'word'; }
      else if ('(),;.'.includes(c)) { end = i + 1; type = c; }
      else { end = i + 1; type = 'op'; }
      out.push({ type, text: s.slice(i, end), space, at: i });
      space = false; i = end;
    }
    let depth = 0;
    for (const t of out) {
      if (t.type === '(') depth++;
      if (t.type === ')' && --depth < 0) L.fail(`Line ${lineAt(t.at)}: there is a ")" with no matching "(".`);
      if (t.type === ';' && depth > 0) L.fail(`Line ${lineAt(t.at)}: a "(" before this ";" is never closed.`);
    }
    if (depth > 0) L.fail(`A "(" is never closed (${depth} missing ")").`);
    return out;
  }

  /** Standard SQL quoting first; if that leaves a quote open, try MySQL-style backslash escapes. */
  function tokenizeAny(sql) {
    try { return { toks: tokenize(sql, false), backslash: false }; } catch (e) {
      if (!/never closed with ['"]/.test(e.message)) throw e;
      try { return { toks: tokenize(sql, true), backslash: true }; } catch (e2) { throw e; }
    }
  }

  function format(sql, o) {
    const { toks, backslash } = tokenizeAny(sql);
    const unit = o.indent === 'tab' ? '\t' : ' '.repeat(o.indent === '4' ? 4 : 2);
    const kcase = w => o.case === 'upper' ? w.toUpperCase() : o.case === 'lower' ? w.toLowerCase() : w;
    const lines = [];
    let line = '', level = 0, base = 0, context = '', between = false, unary = false, forceNew = false;
    const parens = [], cases = [];
    const newline = lv => { if (line.trim()) lines.push(line.replace(/\s+$/, '')); level = Math.max(0, lv); line = unit.repeat(level); forceNew = false; };
    const inInline = () => parens.length > 0 && parens[parens.length - 1].type === 'inline';
    const prev = () => line.trim() ? line.replace(/\s+$/, '') : '';
    function write(text, t, opts) {
      if (forceNew) newline(level);
      const p = prev();
      const empty = !p;
      const tight = !(/-$/.test(p) && text[0] === '-') && ((opts && opts.tight) || empty || unary || /[(.]$/.test(p) || p.endsWith('::') ||
        [',', ')', '.', ';'].includes(text) || text === '::' || (t && t.type === '(' && !t.space && /[\p{L}\p{N}_"`\]]$/u.test(p) && !(opts && opts.kw)));   // "- -3" must not become a "--" comment
      line = (tight ? line.replace(/\s+$/, '') + (empty ? '' : '') : line.replace(/\s+$/, '') + ' ') + text;
      if (empty && !line.startsWith(unit.repeat(level))) line = unit.repeat(level) + text;
      unary = false;
    }
    const isWord = (t, w) => t && t.type === 'word' && t.text.toUpperCase() === w;
    const nextSig = k => { while (k < toks.length && /comment/.test(toks[k].type)) k++; return toks[k]; };
    let statements = 0, sawContent = false;
    for (let i = 0; i < toks.length; i++) {
      const t = toks[i], before = toks[i - 1];
      const afterDot = before && before.type === '.';
      if (t.type === 'lcomment') { if (forceNew) newline(level); if (prev()) line += ' '; else line = unit.repeat(level); line += t.text; forceNew = true; continue; }
      if (t.type === 'bcomment') { write(t.text, t); continue; }
      sawContent = true;
      if (t.type === 'word' && !afterDot) {
        // multi-word clause phrase?
        let hit = null, used = 0;
        const isDistinctFrom = isWord(t, 'FROM') && isWord(before, 'DISTINCT') && (isWord(toks[i - 2], 'IS') || isWord(toks[i - 2], 'NOT'));
        if (!inInline() && !isDistinctFrom) {
          for (const ph of PHRASES) {
            let k = i, ok = true;
            for (const w of ph.words) { const tk = toks[k]; if (!isWord(tk, w)) { ok = false; break; } k++; }
            if (ok) { hit = ph; used = ph.words.length; break; }
          }
        }
        if (hit) {
          const text = toks.slice(i, i + used).map(x => kcase(x.text)).join(' ');
          i += used - 1;
          if (hit.kind === 'block') { newline(base); write(text, null, { kw: true }); newline(base + 1); context = hit.words[0]; }
          else if (hit.kind === 'setop') { newline(base); write(text, null, { kw: true }); newline(base); context = ''; }
          else if (hit.kind === 'line') { newline(base); write(text, null, { kw: true }); context = hit.words[0]; }
          else { newline(base + 1); write(text, null, { kw: true }); context = 'JOIN'; }
          between = false;
          continue;
        }
        const U = t.text.toUpperCase();
        if ((U === 'AND' || U === 'OR') && !inInline() && !between && !cases.length) {
          newline(base + (context === 'JOIN' ? 2 : 1)); write(kcase(t.text), t); continue;
        }
        if (U === 'AND' && between) between = false;
        if (U === 'BETWEEN') between = true;
        if (U === 'CASE') { write(kcase(t.text), t); cases.push(level); continue; }
        if ((U === 'WHEN' || U === 'ELSE') && cases.length) { newline(cases[cases.length - 1] + 1); write(kcase(t.text), t); continue; }
        if (U === 'END' && cases.length) { newline(cases.pop()); write(kcase(t.text), t); continue; }
        write(KEYWORDS.has(t.text.toLowerCase()) ? kcase(t.text) : t.text, t);
        continue;
      }
      if (t.type === '(') {
        const n = nextSig(i + 1);
        if (isWord(n, 'SELECT') || isWord(n, 'WITH')) {
          write('(', t, { kw: true });
          parens.push({ type: 'sub', base, context, cases: cases.splice(0) });
          base += 2; context = '';
        } else { write('(', t); parens.push({ type: 'inline' }); }
        continue;
      }
      if (t.type === ')') {
        const p = parens.pop();
        if (p.type === 'sub') { base = p.base; context = p.context; cases.push(...p.cases); newline(base + 1); line = unit.repeat(base + 1) + ')'; }
        else write(')', t);
        continue;
      }
      if (t.type === ',') { write(',', t); if (!inInline() && !cases.length) newline(base + 1); continue; }
      if (t.type === ';') {
        write(';', t); newline(0); lines.push('');
        base = 0; context = ''; between = false; cases.length = 0; statements++; sawContent = false;
        continue;
      }
      if (t.type === 'op') {
        const p = prev();
        write(t.text, t, t.text === '::' ? { tight: true } : null);
        // a + or - right after an operator, "(", "," or a keyword is a sign: no space after it
        if ((t.text === '-' || t.text === '+') && (!p || /[(,=<>!*\/+-]$/.test(p) || /\b(SELECT|WHERE|AND|OR|THEN|ELSE|WHEN|RETURNING|BY|SET|VALUES)$/i.test(p))) unary = true;
        if (t.text === '::') unary = true;
        continue;
      }
      write(t.text, t);
    }
    newline(0);
    if (sawContent) statements++;
    while (lines.length && lines[lines.length - 1] === '') lines.pop();
    return { text: lines.join('\n') + '\n', statements, tokens: toks.length, backslash };
  }

  const spec = {
    inputs: [
      { id: 'sql', label: 'SQL', type: 'textarea', rows: 8, wide: true,
        value: "select o.id, c.name, sum(o.total) as total from orders o left join customers c on c.id = o.customer_id where o.status = 'paid' and o.created_at between '2026-01-01' and '2026-06-30' group by o.id, c.name having sum(o.total) > 5000 order by total desc limit 10;" },
      { id: 'case', label: 'Keywords', type: 'select', value: 'upper', options: [{ value: 'upper', label: 'UPPER CASE' }, { value: 'lower', label: 'lower case' }, { value: 'keep', label: 'As typed' }] },
      { id: 'indent', label: 'Indent', type: 'select', value: '2', options: [{ value: '2', label: '2 spaces' }, { value: '4', label: '4 spaces' }, { value: 'tab', label: 'Tab' }] }
    ],
    compute(v) {
      const sql = String(v.sql === undefined ? '' : v.sql);
      if (!sql.trim()) L.fail('Paste a SQL query to format.');
      if (sql.length > 1000000) L.fail('The SQL is too long (over 1,000,000 characters).');
      if (!['upper', 'lower', 'keep'].includes(v.case)) L.fail('Choose how to write keywords.');
      const r = format(sql, v);
      return {
        items: [{ label: 'Statements', value: String(r.statements) }, { label: 'Lines', value: String(r.text.trimEnd().split('\n').length) }, { label: 'Tokens', value: String(r.tokens) }],
        text: r.text, filename: 'query.sql',
        note: (r.backslash ? 'Strings were read with MySQL-style backslash escapes (\\\' inside quotes). ' : '') + 'Only spaces, line breaks and keyword case change; every name, value and comment stays as written. Brackets and quotes are checked, but the query is not run or fully validated.'
      };
    }
  };
  return { meta, spec, tokenize, format };
});
