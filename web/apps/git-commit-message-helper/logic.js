(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'git-commit-message-helper', name: 'Git Commit Message Helper', tagline: 'Write conventional commit messages',
    features: ['Conventional Commits header: type(scope)!: description', 'Body wrapped at 72 characters, bullets kept', 'BREAKING CHANGE and Closes #123 footers',
      'Checks length, full stop, capital letter and imperative mood', 'Shows the version bump and a ready git commit command'] };

  const TYPES = [
    ['feat', 'feat: a new feature'], ['fix', 'fix: a bug fix'], ['docs', 'docs: documentation only'], ['style', 'style: formatting, no code change'],
    ['refactor', 'refactor: code change that is not a fix or feature'], ['perf', 'perf: faster or lighter'], ['test', 'test: adding or fixing tests'],
    ['build', 'build: build system or dependencies'], ['ci', 'ci: CI configuration'], ['chore', 'chore: other maintenance'], ['revert', 'revert: undo an earlier commit']];
  const TYPE_IDS = TYPES.map(t => t[0]);
  // Words that show the description is not in the imperative ("add", not "added" or "adds").
  const NOT_IMPERATIVE = { added: 'add', adds: 'add', adding: 'add', fixed: 'fix', fixes: 'fix', fixing: 'fix', updated: 'update', updates: 'update', updating: 'update',
    removed: 'remove', removes: 'remove', removing: 'remove', changed: 'change', changes: 'change', changing: 'change', created: 'create', creates: 'create',
    improved: 'improve', improves: 'improve', refactored: 'refactor', refactors: 'refactor', deleted: 'delete', deletes: 'delete', renamed: 'rename', renames: 'rename',
    moved: 'move', moves: 'move', implemented: 'implement', implements: 'implement', made: 'make', makes: 'make', bumped: 'bump', bumps: 'bump', upgraded: 'upgrade',
    upgrades: 'upgrade', merged: 'merge', merges: 'merge', reverted: 'revert', reverts: 'revert', cleaned: 'clean', cleans: 'clean', replaced: 'replace', replaces: 'replace' };

  /** Word-wrap text at `width`, keeping blank lines between paragraphs and one line per bullet (with a hanging indent). */
  function wrap(text, width) {
    const out = [];
    const paras = String(text || '').replace(/\r\n?/g, '\n').split(/\n\s*\n/).map(p => p.replace(/^\n+|\s+$/g, '')).filter(p => p.trim());
    paras.forEach((p, pi) => {
      if (pi) out.push('');
      // Each bullet starts a new item; other lines in a paragraph run together.
      const items = [];
      for (const line of p.split('\n')) {
        const b = /^(\s*)([-*+]|\d+[.)])\s+(.*)$/.exec(line);
        if (b || !items.length) items.push({ lead: b ? b[1] + b[2] + ' ' : '', text: b ? b[3] : line.trim() });
        else items[items.length - 1].text += ' ' + line.trim();
      }
      for (const it of items) {
        const indent = ' '.repeat(it.lead.length);
        let cur = it.lead;
        let empty = true;
        for (const w of it.text.split(/\s+/).filter(Boolean)) {
          if (!empty && cur.length + 1 + w.length > width) { out.push(cur); cur = indent + w; }
          else { cur += (empty ? '' : ' ') + w; }
          empty = false;
        }
        out.push(cur);
      }
    });
    return out.join('\n');
  }

  /** Issue references like 12, #12 or owner/repo#12. */
  function parseIssues(text) {
    return String(text || '').split(/[\s,]+/).filter(Boolean).map(t => {
      const m = /^((?:[\w.-]+\/[\w.-]+)?#)?(\d{1,9})$/.exec(t);
      if (!m) L.fail(`"${t}" is not an issue number. Write issues like 12, #12 or owner/repo#12.`);
      return (m[1] || '#') + m[2];
    });
  }

  function shellQuote(s) { return "'" + s.replace(/'/g, "'\\''") + "'"; }

  function build(v) {
    const type = String(v.type || '');
    if (!TYPE_IDS.includes(type)) L.fail('Choose a commit type such as feat or fix.');
    const scope = String(v.scope || '').trim();
    if (scope && !/^[\w$./-]+(,\s?[\w$./-]+)*$/.test(scope)) L.fail('Scope should be one word or path, like api or ui/login (no spaces or brackets).');
    if (scope.length > 40) L.fail('Keep the scope under 40 characters.');
    const subject = String(v.subject || '').trim().replace(/\s+/g, ' ');
    if (!subject) L.fail('Write a short description of the change, like "add OTP login".');
    if (subject.length > 200) L.fail('The description is very long; keep it to one short line and put details in the body.');
    const wRaw = String(v.width === undefined || v.width === '' ? '72' : v.width).trim();
    if (!/^\d+$/.test(wRaw)) L.fail('Enter a valid number for Wrap body at (a whole number like 72).');
    const width = L.num(wRaw, 'Wrap body at', { integer: true, min: 50, max: 120 });
    const breaking = !!v.breaking;
    const note = String(v.breakingNote || '').trim().replace(/\s+/g, ' ');
    const issues = parseIssues(v.issues);
    const header = `${type}${scope ? '(' + scope + ')' : ''}${breaking ? '!' : ''}: ${subject}`;
    const body = wrap(v.body, width);
    const footers = [];
    if (breaking && note) footers.push(wrap('BREAKING CHANGE: ' + note, width));
    issues.forEach(i => footers.push('Closes ' + i));
    const parts = [header, body, footers.join('\n')].filter(Boolean);
    const message = parts.join('\n\n');

    const checks = [];
    const len = [...header].length;
    checks.push(['Header length', len <= 50 ? 'OK' : len <= 72 ? 'OK' : 'Fix', len <= 50 ? `${len} characters (50 or fewer is ideal)` : len <= 72 ? `${len} characters: fine, but 50 or fewer reads best` : `${len} characters: over 72, so GitHub and git log cut it off. Shorten it and move detail to the body.`]);
    checks.push(['No full stop at the end', /[.。]$/.test(subject) ? 'Fix' : 'OK', /[.。]$/.test(subject) ? 'Remove the full stop at the end of the description.' : 'Good']);
    const first = subject.split(' ')[0];
    const sentenceCase = /^\p{Lu}\p{Ll}/u.test(first);
    checks.push(['Starts in lower case', sentenceCase ? 'Fix' : 'OK', sentenceCase ? `Write "${first[0].toLowerCase() + first.slice(1)}", not "${first}" (the usual Conventional Commits style).` : 'Good']);
    const fix = NOT_IMPERATIVE[first.toLowerCase()];
    checks.push(['Imperative mood', fix ? 'Fix' : 'OK', fix ? `Write it as a command: "${fix} …" instead of "${first} …" (as in "this commit will ${fix} …").` : 'Good']);
    if (breaking) checks.push(['Breaking change explained', note ? 'OK' : 'Tip', note ? 'BREAKING CHANGE footer added' : 'The ! marks it as breaking; add a note so users know what to change.']);
    const longLine = message.split('\n').slice(1).find(l => l.length > width && !/\s/.test(l.trim()));
    if (longLine) checks.push(['Body width', 'Tip', 'A single word or link is longer than the wrap width; it is kept whole.']);

    if (body.split('\n').some(l => /^#/.test(l))) checks.push(['Lines starting with #', 'Tip', 'Git removes lines that start with # when you edit the message in an editor; indent them or reword.']);
    const bump = breaking ? 'major (x.0.0)' : type === 'feat' ? 'minor (0.x.0)' : ['fix', 'perf', 'revert'].includes(type) ? 'patch (0.0.x)' : 'none (no release)';
    const command = 'git commit ' + parts.map(p => '-m ' + shellQuote(p)).join(' ');
    return { header, message, checks, bump, command, length: len };
  }

  const spec = {
    inputs: [
      { id: 'type', label: 'Type', type: 'select', value: 'feat', options: TYPES.map(([value, label]) => ({ value, label })) },
      { id: 'scope', label: 'Scope (optional)', type: 'text', value: 'auth', placeholder: 'e.g. api, ui/login' },
      { id: 'subject', label: 'Short description', type: 'text', value: 'add login with SMS one-time code', wide: true, placeholder: 'add …, fix …, remove …' },
      { id: 'body', label: 'Body: why and what changed (optional)', type: 'textarea', rows: 5, value: 'Users in areas with weak data can now sign in with a 6-digit code sent by SMS instead of an email link.\n\n- codes expire after 5 minutes\n- 3 wrong tries lock the code' },
      { id: 'breaking', label: 'Breaking change', type: 'checkbox', value: false },
      { id: 'breakingNote', label: 'What breaks (for the BREAKING CHANGE note)', type: 'text', value: '', wide: true },
      { id: 'issues', label: 'Closes issues (optional)', type: 'text', value: '#42', placeholder: 'e.g. 12, #15, org/repo#7' },
      { id: 'width', label: 'Wrap body at (characters)', type: 'number', value: '72' }
    ],
    compute(v) {
      const r = build(v);
      const fixes = r.checks.filter(c => c[1] === 'Fix').length;
      return {
        items: [{ label: 'Header', value: r.header }, { label: 'Header length', value: `${r.length} / 72` }, { label: 'Checks', value: fixes ? `${fixes} thing(s) to fix` : 'All good' },
          { label: 'Version bump (semantic-release default rules)', value: r.bump }, { label: 'Command (bash, zsh, Git Bash)', value: r.command }],
        text: r.message, filename: 'COMMIT_EDITMSG',
        table: { columns: ['Check', 'Result', 'Details'], rows: r.checks },
        note: 'Copy the text into your editor, or run the command: each -m becomes its own paragraph. In PowerShell or cmd, paste the message into your editor instead.'
      };
    }
  };
  return { meta, spec, build, wrap, parseIssues };
});
