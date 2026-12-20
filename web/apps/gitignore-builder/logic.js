(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'gitignore-builder', name: '.gitignore Builder', tagline: 'Build a .gitignore from common language templates',
    features: ['Templates for 20 languages, frameworks, editors and operating systems', 'Type names or short forms (js, py, cs, vscode)', 'Repeated rules removed without changing what is ignored', 'Add your own rules at the end', 'Download as .gitignore'] };
  // Condensed from the community templates at github.com/github/gitignore.
  const T = {
    node: ['Node', 'node_modules/', 'npm-debug.log*', 'yarn-debug.log*', 'yarn-error.log*', 'pnpm-debug.log*', '.npm/', '.yarn/cache/', '.pnp.*', 'coverage/', '.nyc_output/', 'dist/', 'build/', '.next/', '.nuxt/', '.cache/', '.parcel-cache/', '.eslintcache', '*.tsbuildinfo', '.env', '.env.*', '!.env.example'],
    python: ['Python', '__pycache__/', '*.py[cod]', '*$py.class', '*.so', 'build/', 'dist/', '*.egg-info/', '.eggs/', '*.egg', '.venv/', 'venv/', 'env/', '.pytest_cache/', '.mypy_cache/', '.ruff_cache/', '.tox/', '.coverage', 'htmlcov/', '.ipynb_checkpoints/', 'instance/', '.env'],
    django: ['Django', '*.log', 'local_settings.py', 'db.sqlite3', 'db.sqlite3-journal', 'media/', 'staticfiles/'],
    java: ['Java', '*.class', '*.jar', '*.war', '*.ear', '*.log', 'hs_err_pid*', 'replay_pid*', 'target/', '.gradle/', 'build/', '!gradle/wrapper/gradle-wrapper.jar'],
    android: ['Android', '*.apk', '*.aab', '*.ap_', '*.dex', '.gradle/', 'build/', 'local.properties', 'captures/', '.externalNativeBuild/', '.cxx/', '*.jks', '*.keystore', '.idea/'],
    kotlin: ['Kotlin', '*.class', '*.jar', '.gradle/', 'build/', '.kotlin/', 'out/'],
    go: ['Go', '*.exe', '*.exe~', '*.dll', '*.so', '*.dylib', '*.test', '*.out', 'go.work', 'go.work.sum', 'vendor/', '.env'],
    rust: ['Rust', 'target/', '**/*.rs.bk', '*.pdb'],
    c: ['C / C++', '*.o', '*.obj', '*.a', '*.lib', '*.so', '*.so.*', '*.dylib', '*.dll', '*.exe', '*.out', '*.app', '*.d', '*.gch', '*.pch', 'build/', 'cmake-build-*/', 'CMakeFiles/', 'CMakeCache.txt'],
    dotnet: ['C# / .NET (Visual Studio)', 'bin/', 'obj/', '[Dd]ebug/', '[Rr]elease/', '*.user', '*.suo', '*.userosscache', '*.sln.docstates', '.vs/', '*.nupkg', 'packages/', 'TestResults/', '*.log'],
    php: ['PHP / Laravel', 'vendor/', 'composer.phar', '.env', '.env.backup', '.phpunit.result.cache', 'node_modules/', 'public/hot', 'public/storage', 'storage/*.key', 'storage/logs/', 'bootstrap/cache/*.php'],
    ruby: ['Ruby / Rails', '*.gem', '.bundle/', 'vendor/bundle/', 'log/*', 'tmp/*', '!log/.keep', '!tmp/.keep', 'coverage/', '.byebug_history', 'config/master.key', '.env'],
    flutter: ['Flutter / Dart', '.dart_tool/', '.flutter-plugins', '.flutter-plugins-dependencies', '.packages', '.pub-cache/', '.pub/', 'build/', '*.iml', '.metadata', 'android/local.properties', 'ios/Pods/', 'ios/Flutter/Generated.xcconfig'],
    swift: ['Swift / Xcode', 'xcuserdata/', '*.xcuserstate', 'DerivedData/', '*.ipa', '*.dSYM.zip', '*.dSYM', 'build/', 'Pods/', 'Carthage/Build/', '.build/', '.swiftpm/'],
    unity: ['Unity', '/[Ll]ibrary/', '/[Tt]emp/', '/[Oo]bj/', '/[Bb]uild/', '/[Bb]uilds/', '/[Ll]ogs/', '/[Uu]ser[Ss]ettings/', '*.csproj', '*.sln', '*.pidb', '*.apk', '*.aab', 'crashlytics-build.properties'],
    macos: ['macOS', '.DS_Store', '.AppleDouble', '.LSOverride', '._*', '.Spotlight-V100', '.Trashes'],
    windows: ['Windows', 'Thumbs.db', 'Thumbs.db:encryptable', 'ehthumbs.db', 'Desktop.ini', '$RECYCLE.BIN/', '*.lnk'],
    linux: ['Linux', '*~', '.fuse_hidden*', '.directory', '.Trash-*', '.nfs*'],
    vscode: ['VS Code', '.vscode/*', '!.vscode/settings.json', '!.vscode/tasks.json', '!.vscode/launch.json', '!.vscode/extensions.json', '*.code-workspace', '.history/'],
    jetbrains: ['JetBrains (IntelliJ, Android Studio, PyCharm)', '.idea/', '*.iml', '*.iws', '*.ipr', 'out/'],
    vim: ['Vim', '[._]*.s[a-v][a-z]', '!*.svg', '[._]*.sw[a-p]', 'Session.vim', 'tags', '[._]*.un~']
  };
  const ALIAS = { js: 'node', javascript: 'node', ts: 'node', typescript: 'node', nodejs: 'node', npm: 'node', react: 'node', vue: 'node', angular: 'node', nextjs: 'node',
    py: 'python', python3: 'python', cpp: 'c', 'c++': 'c', cplusplus: 'c', csharp: 'dotnet', 'c#': 'dotnet', cs: 'dotnet', net: 'dotnet', '.net': 'dotnet', visualstudio: 'dotnet',
    laravel: 'php', rails: 'ruby', rb: 'ruby', dart: 'flutter', xcode: 'swift', ios: 'swift', mac: 'macos', osx: 'macos', win: 'windows', code: 'vscode', vsc: 'vscode',
    intellij: 'jetbrains', idea: 'jetbrains', pycharm: 'jetbrains', androidstudio: 'jetbrains', golang: 'go', rs: 'rust', kt: 'kotlin', nvim: 'vim', neovim: 'vim' };

  function resolveNames(text) {
    const names = String(text || '').split(/[,\n]/).map(s => s.trim().toLowerCase().replace(/\s+/g, '')).filter(Boolean);
    const out = [];
    for (const n of names) {
      const key = T[n] ? n : ALIAS[n];
      if (!key) L.fail(`"${n}" is not a template here. Choose from: ${Object.keys(T).join(', ')}.`);
      if (!out.includes(key)) out.push(key);
    }
    return out;
  }

  /** Rough regex for a gitignore glob (enough to tell whether two rules can touch the same file). */
  function globRe(p) {
    let s = p.replace(/^!/, '').replace(/^\//, '').replace(/^\*\*\//, '').replace(/\/$/, '');
    let re = '';
    for (let i = 0; i < s.length; i++) {
      const c = s[i];
      if (c === '*' && s[i + 1] === '*') { re += '.*'; i++; }
      else if (c === '*') re += '[^/]*';
      else if (c === '?') re += '[^/]';
      else if (c === '[') { const j = s.indexOf(']', i + 1); if (j < 0) { re += '\\['; continue; } re += '[' + s.slice(i + 1, j).replace(/^!/, '^').replace(/\\/g, '\\\\') + ']'; i = j; }
      else re += c.replace(/[.+^${}()|\\]/g, '\\$&');
    }
    return new RegExp('^(.*/)?' + re + '(/.*)?$');
  }
  function sample(p) {
    return p.replace(/^!/, '').replace(/^\//, '').replace(/^\*\*\//, '').replace(/\/$/, '')
      .replace(/\[!?([^\]])[^\]]*\]/g, '$1').replace(/\*\*/g, 'a').replace(/[*?]/g, 'a');
  }
  /** Could rule a and negation n ever apply to the same path? */
  function mayOverlap(a, n) {
    try { return globRe(a).test(sample(n)) || globRe(n).test(sample(a)); } catch (e) { return true; }
  }

  /**
   * Join sections, dropping a rule already written earlier. A repeat is kept when a "!" rule that
   * could touch the same files came in between, because then the later line changes what is ignored.
   */
  function build(sections) {
    const lines = [], firstAt = new Map(), negations = [];
    let removed = 0, rules = 0;
    sections.forEach(({ title, rules: rs }, si) => {
      if (si) lines.push('');
      lines.push('# ' + title);
      for (const raw of rs) {
        const r = raw.replace(/\s+$/, '');
        if (!r || r.startsWith('#')) { if (r) lines.push(r); continue; }
        if (firstAt.has(r) && !negations.some(n => n.at > firstAt.get(r) && mayOverlap(r, n.rule))) { removed++; continue; }
        firstAt.set(r, lines.length);
        if (r.startsWith('!')) negations.push({ rule: r, at: lines.length });
        lines.push(r); rules++;
      }
    });
    return { text: lines.join('\n') + '\n', removed, rules };
  }

  const spec = {
    inputs: [
      { id: 'templates', label: 'Templates (comma separated)', type: 'text', value: 'node, python', wide: true,
        help: 'Available: ' + Object.keys(T).join(', ') + '. Short forms like js, py, cs, cpp, vscode work too.' },
      { id: 'os', label: 'Operating system files', type: 'select', value: 'all', options: [{ value: 'all', label: 'macOS, Windows and Linux' }, { value: 'macos', label: 'macOS only' }, { value: 'windows', label: 'Windows only' }, { value: 'linux', label: 'Linux only' }, { value: 'none', label: 'None' }] },
      { id: 'editor', label: 'Editor files', type: 'select', value: 'vscode', options: [{ value: 'none', label: 'None' }, { value: 'vscode', label: 'VS Code' }, { value: 'jetbrains', label: 'JetBrains' }, { value: 'both', label: 'VS Code and JetBrains' }] },
      { id: 'custom', label: 'Your own rules (one per line, optional)', type: 'textarea', rows: 3, value: 'uploads/\n*.sqlite' }
    ],
    compute(v) {
      const keys = resolveNames(v.templates);
      const osMap = { all: ['macos', 'windows', 'linux'], macos: ['macos'], windows: ['windows'], linux: ['linux'], none: [] };
      const edMap = { none: [], vscode: ['vscode'], jetbrains: ['jetbrains'], both: ['vscode', 'jetbrains'] };
      if (!osMap[v.os]) L.fail('Choose which operating system files to ignore.');
      if (!edMap[v.editor]) L.fail('Choose which editor files to ignore.');
      for (const k of osMap[v.os].concat(edMap[v.editor])) if (!keys.includes(k)) keys.push(k);
      const custom = L.lines(v.custom).map(s => s.replace(/\s+$/, '')).filter(s => s.trim());
      if (custom.length > 500) L.fail('Keep your own rules under 500 lines.');
      custom.forEach((c, i) => { if (/^\s/.test(c)) L.fail(`Your rule ${i + 1} starts with a space, which git treats as part of the name. Remove the space.`); });
      if (!keys.length && !custom.length) L.fail('Pick at least one template or add your own rules.');
      const sections = keys.map(k => ({ title: T[k][0], rules: T[k].slice(1) }));
      if (custom.length) sections.push({ title: 'Project specific', rules: custom });
      const r = build(sections);
      return {
        items: [{ label: 'Templates', value: keys.map(k => T[k][0]).join(', ') }, { label: 'Rules', value: String(r.rules) }, { label: 'Repeated rules removed', value: String(r.removed) }],
        text: r.text, filename: '.gitignore',
        table: { columns: ['Section', 'Rules'], rows: sections.map(s => [s.title, s.rules.filter(x => x.trim() && !x.startsWith('#')).length]) },
        note: 'Save as .gitignore in the top folder of the repository. Files git already tracks stay tracked: run  git rm --cached <file>  to stop tracking one.'
      };
    }
  };
  return { meta, spec, resolveNames, build, mayOverlap, T };
});
