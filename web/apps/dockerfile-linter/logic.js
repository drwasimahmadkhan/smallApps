(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'dockerfile-linter', name: 'Dockerfile Linter', tagline: 'Flag common Dockerfile mistakes',
    features: ['About 40 checks: untagged or latest base images, apt-get and pip habits, shell-form CMD, root user, bad ports and more',
      'Rule codes match Hadolint (DL…) and Docker build checks, so you can look each one up',
      'Line continuations, comments, heredocs and multi-stage builds understood',
      'Ignore rules here or with a # hadolint ignore=DL3008 comment above a line'] };

  // [severity, message]. DL codes are Hadolint's, CamelCase names are Docker build checks, SA- are this app's own.
  const RULES = {
    DL3000: ['error', 'Use an absolute WORKDIR path (start it with /).'],
    DL3001: ['info', 'This command makes little sense inside a container (ssh, vim, service, ps, top, kill, mount, …).'],
    DL3002: ['warning', 'The last USER is root. Switch to a non-root user for the running container.'],
    DL3003: ['warning', 'Use WORKDIR to change directory instead of cd inside RUN.'],
    DL3004: ['error', 'Do not use sudo: RUN already runs as root, and sudo behaves unpredictably in containers.'],
    DL3006: ['warning', 'Always tag the base image version explicitly (for example node:20-alpine).'],
    DL3007: ['warning', 'The latest tag can change under you at any time; pin a version.'],
    DL3008: ['warning', 'Pin versions in apt-get install (package=version).'],
    DL3009: ['info', 'Delete the apt lists after installing (rm -rf /var/lib/apt/lists/*) in the same RUN to keep the image small.'],
    DL3011: ['error', 'Valid ports are 0 to 65535.'],
    DL3013: ['warning', 'Pin versions in pip install (package==version) or use a requirements file.'],
    DL3014: ['warning', 'Use the -y switch with apt-get install, or the build stops at the prompt.'],
    DL3015: ['info', 'Add --no-install-recommends to apt-get install to avoid extra packages.'],
    DL3018: ['warning', 'Pin versions in apk add (package=version).'],
    DL3019: ['info', 'Use apk add --no-cache instead of keeping the package index in the image.'],
    DL3020: ['error', 'Use COPY instead of ADD for local files and folders (ADD is for URLs and tar archives).'],
    DL3021: ['error', 'COPY with more than one source needs a destination folder ending in /.'],
    DL3022: ['warning', 'COPY --from should name a stage defined earlier (FROM … AS name).'],
    DL3024: ['error', 'Stage names (FROM … AS name) must be unique.'],
    DL3025: ['warning', 'Use JSON form for CMD and ENTRYPOINT (["node", "app.js"]) so signals reach your process.'],
    DL3027: ['warning', 'Do not use apt in scripts; use apt-get or apt-cache.'],
    DL3042: ['warning', 'Use pip install --no-cache-dir to keep the pip cache out of the image.'],
    DL3059: ['info', 'Several RUN instructions in a row; consider joining them with && to save layers.'],
    DL4000: ['error', 'MAINTAINER is deprecated; use LABEL maintainer="name@example.com".'],
    DL4003: ['warning', 'Several CMD instructions in one stage: only the last one takes effect.'],
    DL4004: ['error', 'Several ENTRYPOINT instructions in one stage: only the last one takes effect.'],
    DL4006: ['warning', 'A pipe hides failures of the first command. Add SHELL ["/bin/bash", "-o", "pipefail", "-c"] before this RUN.'],
    ConsistentInstructionCasing: ['info', 'Instructions mix upper and lower case; write them all in one case (UPPER is usual).'],
    FromAsCasing: ['warning', 'The casing of FROM and AS do not match.'],
    LegacyKeyValueFormat: ['warning', 'Use the ENV KEY=value form; ENV KEY value is a legacy format.'],
    SecretsUsedInArgOrEnv: ['warning', 'This ARG/ENV looks like a secret. Values stay readable in the image history; use build secrets (RUN --mount=type=secret) instead.'],
    MultipleInstructionsDisallowed: ['warning', 'Several HEALTHCHECK instructions in one stage: only the last one takes effect.'],
    NoEmptyContinuation: ['info', 'Empty line inside a continued instruction; this is deprecated and may become an error.'],
    'SA-FROMFIRST': ['error', 'A Dockerfile must start with FROM (only ARG may come before it).'],
    'SA-UNKNOWN': ['error', 'Unknown instruction; Docker will refuse to build.'],
    'SA-JSONQUOTES': ['error', 'This looks like JSON form but is not valid JSON (JSON needs double quotes), so Docker runs it as a shell command.'],
    'SA-APTUPDATE': ['warning', 'apt-get update alone in a RUN is cached separately, so later installs can use a stale package list. Combine update and install in one RUN.'],
    'SA-NOUSER': ['info', 'No USER instruction in the final stage: the container runs as root.'],
    'SA-EMPTYARGS': ['error', 'This instruction has no arguments.']
  };
  const INSTR = new Set(['FROM', 'RUN', 'CMD', 'LABEL', 'MAINTAINER', 'EXPOSE', 'ENV', 'ADD', 'COPY', 'ENTRYPOINT', 'VOLUME', 'USER', 'WORKDIR', 'ARG', 'ONBUILD', 'STOPSIGNAL', 'HEALTHCHECK', 'SHELL']);
  const POINTLESS = new Set(['ssh', 'vim', 'shutdown', 'service', 'ps', 'free', 'top', 'kill', 'mount', 'ifconfig']);
  // Same word list as Docker's SecretsUsedInArgOrEnv check: a whole part of the name (split on _ - .), and names with "public" are skipped.
  const SECRET_WORDS = new Set(['apikey', 'auth', 'credential', 'credentials', 'key', 'password', 'pword', 'passwd', 'secret', 'token']);
  const looksSecret = k => { const parts = k.toLowerCase().split(/[_.-]+/); return !parts.includes('public') && parts.some(p => SECRET_WORDS.has(p)); };

  /** Split a Dockerfile into instructions, joining continuation lines, skipping comments, reading heredocs. */
  function parse(text) {
    const src = String(text || '').replace(/\r\n?/g, '\n').split('\n');
    const out = [], issues = [];
    let esc = '\\', i = 0, pendingIgnore = [], seenInstr = false;
    const endsEsc = s => s.replace(/\s+$/, '').endsWith(esc);
    while (i < src.length) {
      const line = src[i];
      if (!line.trim() || /^\s*#/.test(line)) {
        const d = /^\s*#\s*escape\s*=\s*([\\`])\s*$/i.exec(line);
        if (d && !seenInstr) esc = d[1];
        const ig = /^\s*#\s*hadolint\s+ignore\s*=\s*([\w\s,-]+)$/i.exec(line);
        if (ig) pendingIgnore = pendingIgnore.concat(ig[1].split(',').map(s => s.trim()).filter(Boolean));
        i++; continue;
      }
      seenInstr = true;
      const start = i + 1;
      let full = line;
      let cont = endsEsc(full);
      if (cont) full = full.replace(/\s+$/, '').slice(0, -1);
      while (cont && i + 1 < src.length) {
        i++;
        const next = src[i];
        if (/^\s*#/.test(next)) continue;
        if (!next.trim()) { issues.push({ line: i + 1, rule: 'NoEmptyContinuation' }); continue; }
        cont = endsEsc(next);
        full += ' ' + (cont ? next.replace(/\s+$/, '').slice(0, -1) : next).trim();
      }
      i++;
      const m = /^\s*(\S+)\s*([\s\S]*)$/.exec(full);
      const word = m[1], args = m[2].trim();
      const ins = { line: start, word, name: word.toUpperCase(), args, ignore: pendingIgnore };
      pendingIgnore = [];
      // Heredocs: RUN <<EOF ... EOF (and COPY). Read the body so its lines are not seen as instructions.
      const hd = /<<(-?)\s*["']?([A-Za-z_][\w]*)["']?/.exec(args);
      if (hd && (ins.name === 'RUN' || ins.name === 'COPY' || ins.name === 'ADD')) {
        const body = [];
        while (i < src.length && (hd[1] ? src[i].trim() : src[i]) !== hd[2]) { body.push(src[i]); i++; }
        i++;
        ins.heredoc = body.join('\n');
      }
      out.push(ins);
    }
    return { instructions: out, issues };
  }

  /** Split shell text into commands (on && || ; | and new lines), respecting quotes. */
  function shellCommands(s) {
    const cmds = []; let words = [], w = '', has = false, q = null, pipe = false;
    const pushWord = () => { if (has) words.push(w); w = ''; has = false; };
    const pushCmd = () => { pushWord(); if (words.length) cmds.push(words); words = []; };
    for (let i = 0; i < s.length; i++) {
      const c = s[i];
      if (q) { if (c === q) q = null; else if (c === '\\' && q === '"' && i + 1 < s.length) w += s[++i]; else w += c; continue; }
      if (c === "'" || c === '"') { q = c; has = true; continue; }
      if (c === '\\' && i + 1 < s.length) { w += s[++i]; has = true; continue; }
      if ((c === '&' || c === '|') && s[i + 1] === c) { pushCmd(); i++; continue; }
      if (c === '|') { pipe = true; pushCmd(); continue; }
      if (c === ';' || c === '\n' || c === '&' || c === '(' || c === ')' || c === '{' || c === '}') { pushCmd(); continue; }
      if (/\s/.test(c)) { pushWord(); continue; }
      w += c; has = true;
    }
    pushCmd();
    return { cmds: cmds.map(ws => { let k = 0; while (k < ws.length && /^[A-Za-z_]\w*=/.test(ws[k])) k++; return ws.slice(k); }).filter(ws => ws.length), pipe };
  }

  function jsonForm(args) {
    if (!args.startsWith('[')) return null;
    try { const a = JSON.parse(args); return Array.isArray(a) && a.every(x => typeof x === 'string') ? a : false; } catch (e) { return false; }
  }

  /** Words after a subcommand, skipping flags (and the values of flags that take one). */
  function packages(words, from, valued) {
    const pk = [];
    for (let k = from; k < words.length; k++) {
      const t = words[k];
      if (t.startsWith('-')) { if (valued.has(t)) k++; continue; }
      pk.push(t);
    }
    return pk;
  }
  const APT_VAL = new Set(['-o', '-t', '--target-release', '-c', '--config-file']);
  const PIP_VAL = new Set(['-r', '--requirement', '-c', '--constraint', '-i', '--index-url', '--extra-index-url', '-t', '--target', '--prefix', '--root', '-f', '--find-links', '--trusted-host', '--platform', '--python-version', '--implementation', '--abi', '--src', '--upgrade-strategy', '--progress-bar', '--log', '--cache-dir', '--proxy', '--retries', '--timeout', '-e', '--editable']);
  const APK_VAL = new Set(['-X', '--repository', '-t', '--virtual', '--arch', '-p', '--root']);

  function checkRun(ins, add, state) {
    const exec = jsonForm(ins.args);
    if (exec === false) add('SA-JSONQUOTES');
    const flagless = ins.args.replace(/^(--[\w-]+(=\S*)?\s+)+/, '');
    const text = (exec ? exec.join(' ') : flagless) + (ins.heredoc ? '\n' + ins.heredoc : '');
    const { cmds, pipe } = shellCommands(text);
    let aptInstall = false, aptUpdate = false, otherInstall = false;
    const unpinned = { apt: [], apk: [], pip: [] };
    for (let ws of cmds) {
      if (ws[0] === 'sudo') { add('DL3004'); ws = ws.slice(1); while (ws.length && ws[0].startsWith('-')) ws = ws.slice(1); if (!ws.length) continue; }
      const cmd = ws[0].replace(/^.*\//, '');
      if (cmd === 'cd') add('DL3003');
      if (POINTLESS.has(cmd)) add('DL3001', `${cmd}: makes little sense inside a container.`);
      if (cmd === 'apt') add('DL3027');
      if (cmd === 'apt-get') {
        const sub = ws.slice(1).find(x => !x.startsWith('-'));
        if (sub === 'update') aptUpdate = true;
        if (sub === 'install') {
          aptInstall = true;
          const flags = ws.filter(x => x.startsWith('-'));
          if (!flags.some(f => f === '--yes' || f === '--assume-yes' || /^-[a-z]*y[a-z]*$/.test(f) || /^-[a-z]*qq/.test(f) || f === '-q=2')) add('DL3014');
          if (!flags.includes('--no-install-recommends') && !/APT::Install-Recommends\s*=\s*(false|0)/i.test(text)) add('DL3015');
          const pk = packages(ws, ws.indexOf('install') + 1, APT_VAL).filter(p => !p.includes('=') && !p.endsWith('.deb') && !/[$`()]/.test(p));
          unpinned.apt.push(...pk);
        }
      }
      if (cmd === 'apk' && ws.includes('add')) {
        otherInstall = true;
        if (!ws.includes('--no-cache')) add('DL3019');
        unpinned.apk.push(...packages(ws, ws.indexOf('add') + 1, APK_VAL).filter(p => !p.includes('=') && !/[$`()]/.test(p)));
      }
      const isPip = /^pip[23]?(\.\d+)?$/.test(cmd) ? 1 : /^python[23]?(\.\d+)?$/.test(cmd) && ws[1] === '-m' && /^pip[23]?$/.test(ws[2] || '') ? 3 : 0;
      if (isPip && ws[isPip] === 'install') {
        otherInstall = true;
        if (!ws.includes('--no-cache-dir') && !state.pipNoCache) add('DL3042');
        if (!ws.some(x => x === '-r' || x === '--requirement' || x.startsWith('--requirement=') || x.startsWith('-r'))) {
          unpinned.pip.push(...packages(ws, isPip + 1, PIP_VAL).filter(p => !/(==|>=|<=|~=|!=|===|@)/.test(p) && !/^[./]/.test(p) && !/\.(whl|tar\.gz|zip)$/.test(p) && !/^(git\+|https?:)/.test(p) && !/[$`()]/.test(p)));
        }
      }
      if (/^(yum|dnf|npm|yarn|pnpm|gem|go)$/.test(cmd) && /^(install|add|i|get)$/.test(ws[1] || '')) otherInstall = true;
    }
    if (unpinned.apt.length) add('DL3008', 'Pin versions in apt-get install: ' + unpinned.apt.join(', ') + '.');
    if (unpinned.apk.length) add('DL3018', 'Pin versions in apk add: ' + unpinned.apk.join(', ') + '.');
    if (unpinned.pip.length) add('DL3013', 'Pin versions in pip install: ' + unpinned.pip.join(', ') + '.');
    if (aptInstall && !/rm\s[^\n]*\/var\/lib\/apt\/lists/.test(text) && !/--mount=type=cache[^\s]*\/var\/(lib|cache)\/apt/.test(ins.args)) add('DL3009');
    if (aptUpdate && !aptInstall && !otherInstall) add('SA-APTUPDATE');
    if (pipe && !exec && !state.pipefail) add('DL4006');
  }

  function stripFlags(args) {
    const flags = {};
    let rest = args;
    let m;
    while ((m = /^--([\w-]+)(?:=(\S*))?\s+/.exec(rest))) { flags[m[1].toLowerCase()] = m[2] === undefined ? true : m[2]; rest = rest.slice(m[0].length); }
    return { flags, rest };
  }
  function splitArgs(s) {
    const j = jsonForm(s);
    if (j) return j;
    return (s.match(/"[^"]*"|'[^']*'|\S+/g) || []).map(x => x.replace(/^["']|["']$/g, ''));
  }

  function lint(text, opts) {
    const o = opts || {};
    if (!String(text || '').trim()) L.fail('Paste a Dockerfile to check.');
    if (String(text).length > 500000) L.fail('The Dockerfile is too long (over 500,000 characters).');
    const ignore = new Set((o.ignore || []).map(s => s.toUpperCase()));
    const { instructions, issues: parseIssues } = parse(text);
    if (!instructions.length) L.fail('No instructions found: the text has only comments or blank lines.');
    const found = [];
    const push = (line, rule, msg, ignoreHere) => {
      if (ignore.has(rule.toUpperCase()) || (ignoreHere || []).some(x => x.toUpperCase() === rule.toUpperCase())) return;
      found.push({ line, rule, severity: RULES[rule][0], message: msg || RULES[rule][1] });
    };
    parseIssues.forEach(p => push(p.line, p.rule));
    const aliases = [], stages = [];
    let stage = null, prev = null, pipefail = false, pipNoCache = false, sawFrom = false;
    const upper = instructions.filter(x => x.word === x.name).length;
    const caseMajorityUpper = upper * 2 >= instructions.length;
    let caseFlagged = false;
    for (const ins of instructions) {
      const add = (rule, msg) => push(ins.line, rule, msg, ins.ignore);
      if (!INSTR.has(ins.name)) { add('SA-UNKNOWN', `Unknown instruction "${ins.word}"; Docker will refuse to build.`); prev = ins; continue; }
      if (!caseFlagged && (caseMajorityUpper ? ins.word !== ins.name : ins.word !== ins.word.toLowerCase())) { add('ConsistentInstructionCasing'); caseFlagged = true; }
      if (!sawFrom && ins.name !== 'FROM' && ins.name !== 'ARG') { add('SA-FROMFIRST'); sawFrom = true; }
      if (!ins.args && ins.name !== 'HEALTHCHECK') { add('SA-EMPTYARGS', `${ins.name} has no arguments.`); prev = ins; continue; }
      switch (ins.name) {
        case 'FROM': {
          sawFrom = true;
          const { rest } = stripFlags(ins.args);
          const parts = rest.split(/\s+/);
          const image = parts[0];
          let alias = null;
          if (parts.length >= 3 && /^as$/i.test(parts[1])) {
            alias = parts[2];
            if ((ins.word === 'FROM') !== (parts[1] === 'AS')) add('FromAsCasing');
            if (aliases.includes(alias.toLowerCase())) add('DL3024', `Stage name "${alias}" is used twice; stage names must be unique.`);
          }
          const low = image.toLowerCase();
          if (!image.includes('$') && low !== 'scratch' && !aliases.includes(low)) {
            const afterSlash = image.slice(image.lastIndexOf('/') + 1);
            if (image.includes('@')) { /* pinned by digest */ } else if (!afterSlash.includes(':')) add('DL3006', `Base image "${image}" has no tag; pin a version (for example ${afterSlash}:1.2).`);
            else if (/:latest$/i.test(afterSlash)) add('DL3007', `"${image}" uses the latest tag, which can change at any time; pin a version.`);
          }
          if (alias) aliases.push(alias.toLowerCase());
          stage = { image, alias, user: null, userLine: 0, cmd: 0, entry: 0, health: 0 };
          stages.push(stage);
          pipefail = false;
          break;
        }
        case 'RUN':
          if (prev && prev.name === 'RUN') add('DL3059');
          checkRun(ins, add, { pipefail, pipNoCache });
          break;
        case 'SHELL':
          pipefail = /pipefail/.test(ins.args);
          break;
        case 'CMD': case 'ENTRYPOINT': {
          const j = jsonForm(ins.args);
          if (j === false) add('SA-JSONQUOTES');
          else if (j === null) add('DL3025');
          if (stage) {
            const key = ins.name === 'CMD' ? 'cmd' : 'entry';
            stage[key]++;
            if (stage[key] === 2) add(ins.name === 'CMD' ? 'DL4003' : 'DL4004');
          }
          break;
        }
        case 'HEALTHCHECK':
          if (stage && ++stage.health === 2) add('MultipleInstructionsDisallowed');
          break;
        case 'MAINTAINER':
          add('DL4000');
          break;
        case 'WORKDIR': {
          const p = ins.args.replace(/^["']|["']$/g, '');
          if (!p.startsWith('/') && !p.startsWith('$') && !/^[A-Za-z]:[\\/]/.test(p)) add('DL3000', `WORKDIR "${p}" is relative; use an absolute path such as /${p.replace(/^\.\//, '')}.`);
          break;
        }
        case 'USER':
          if (stage) { stage.user = ins.args.split(':')[0].trim(); stage.userLine = ins.line; stage.userIgnore = ins.ignore; }
          break;
        case 'EXPOSE':
          for (const tok of ins.args.split(/\s+/)) {
            if (tok.includes('$')) continue;
            const pm = /^(\d+)(?:-(\d+))?(?:\/(tcp|udp|sctp))?$/i.exec(tok);
            if (!pm) { add('DL3011', `"${tok}" is not a port; write ports like 80, 8080/tcp or 8000-8010.`); continue; }
            if (+pm[1] > 65535 || (pm[2] !== undefined && +pm[2] > 65535)) add('DL3011', `Port ${tok} is out of range; valid ports are 0 to 65535.`);
          }
          break;
        case 'ENV': case 'ARG': {
          let keys;
          if (ins.name === 'ENV' && !/^[^\s=]+=/.test(ins.args)) { add('LegacyKeyValueFormat'); keys = [ins.args.split(/\s+/)[0]]; }
          else keys = (ins.args.match(/(?:[^\s"']+|"[^"]*"|'[^']*')+/g) || []).map(t => t.split('=')[0]);
          for (const k of keys) {
            if (looksSecret(k)) add('SecretsUsedInArgOrEnv', `${ins.name} ${k} looks like a secret; values stay readable in the image history. Use build secrets (RUN --mount=type=secret) instead.`);
            if (/^PIP_NO_CACHE_DIR$/i.test(k)) pipNoCache = true;
          }
          break;
        }
        case 'COPY': case 'ADD': {
          const { flags, rest } = stripFlags(ins.args);
          if (jsonForm(rest) === false) add('SA-JSONQUOTES');
          const a = ins.heredoc !== undefined ? [] : splitArgs(rest);
          if (a.length > 2 && !/[\\/]$/.test(a[a.length - 1])) add('DL3021', `${ins.name} has ${a.length - 1} sources, so the destination "${a[a.length - 1]}" must end with /.`);
          if (ins.name === 'COPY' && typeof flags.from === 'string') {
            const f = flags.from.toLowerCase();
            const isIndex = /^\d+$/.test(f) && +f < stages.length - 1;
            if (!aliases.includes(f) && !isIndex && !/[:/]/.test(f) && !f.includes('$')) add('DL3022', `COPY --from=${flags.from}: no earlier stage has that name.`);
          }
          if (ins.name === 'ADD' && a.length >= 2) {
            const srcs = a.slice(0, -1);
            const remote = s => /^(https?|git|ssh):\/\//i.test(s) || /^git@/.test(s);
            const tar = s => /\.(tar|tar\.gz|tgz|tar\.bz2|tbz2?|tar\.xz|txz)$/i.test(s);
            if (srcs.every(s => !remote(s) && !tar(s))) add('DL3020');
          }
          break;
        }
        default: break;
      }
      prev = ins;
    }
    const last = stages[stages.length - 1];
    if (last) {
      if (last.user && /^(root|0)$/.test(last.user)) push(last.userLine, 'DL3002', null, last.userIgnore);
      if (!last.user && o.warnRoot !== false && last.image.toLowerCase() !== 'scratch') push(instructions[instructions.length - 1].line, 'SA-NOUSER');
    }
    found.sort((a, b) => a.line - b.line);
    return { issues: found, instructions: instructions.length, stages: stages.map(s => s.alias ? `${s.image} AS ${s.alias}` : s.image) };
  }

  const ORDER = { error: 0, warning: 1, info: 2 };
  const SAMPLE = 'FROM python:latest\nMAINTAINER ayesha@example.com\nWORKDIR app\nRUN apt-get update\nRUN apt-get install curl git\nCOPY . .\nRUN pip install flask gunicorn\nEXPOSE 8000\nCMD python app.py';

  const spec = {
    inputs: [
      { id: 'dockerfile', label: 'Dockerfile', type: 'textarea', rows: 12, value: SAMPLE, wide: true },
      { id: 'level', label: 'Show', type: 'select', value: 'all', options: [{ value: 'all', label: 'Errors, warnings and tips' }, { value: 'warning', label: 'Errors and warnings' }, { value: 'error', label: 'Errors only' }] },
      { id: 'ignore', label: 'Ignore rules (comma separated)', type: 'text', value: '', placeholder: 'e.g. DL3008, DL3059' },
      { id: 'warnRoot', label: 'Tip when the image never switches away from root', type: 'checkbox', value: true }
    ],
    compute(v) {
      const ignore = String(v.ignore || '').split(/[\s,]+/).filter(Boolean);
      for (const code of ignore) if (!Object.keys(RULES).some(k => k.toUpperCase() === code.toUpperCase())) L.fail(`"${code}" is not a rule this linter knows. Use codes from the Rule column, like DL3008.`);
      if (!ORDER.hasOwnProperty(v.level) && v.level !== 'all') L.fail('Choose which problems to show.');
      const r = lint(v.dockerfile, { ignore, warnRoot: v.warnRoot });
      const cnt = s => r.issues.filter(i => i.severity === s).length;
      const shown = v.level === 'all' ? r.issues : r.issues.filter(i => ORDER[i.severity] <= ORDER[v.level]);
      const verdict = cnt('error') + cnt('warning') === 0 ? (cnt('info') ? 'No errors or warnings, only tips' : 'No problems found') : `${cnt('error')} error(s), ${cnt('warning')} warning(s)`;
      return {
        items: [{ label: 'Result', value: verdict }, { label: 'Errors', value: String(cnt('error')) }, { label: 'Warnings', value: String(cnt('warning')) },
          { label: 'Tips', value: String(cnt('info')) }, { label: 'Instructions checked', value: String(r.instructions) },
          { label: 'Build stages', value: r.stages.length ? r.stages.join(' → ') : 'none' }],
        table: { columns: ['Line', 'Severity', 'Rule', 'Problem'], rows: shown.map(i => [i.line, i.severity, i.rule, i.message]) },
        text: shown.length ? shown.map(i => `line ${i.line}: ${i.severity} ${i.rule}: ${i.message}`).join('\n') : 'No problems to show.',
        note: 'DL codes are the same as Hadolint\'s rules and CamelCase names are Docker\'s own build checks, so you can search either for details. SA- rules are this app\'s extra checks. This is a quick text check, not a build: it does not download images or read your files.'
      };
    }
  };
  return { meta, spec, lint, parse, shellCommands, RULES };
});
