(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'semantic-version-comparator',
    name: 'Semantic Version Comparator',
    tagline: 'Compare versions and see which is newer',
    features: ['SemVer 2.0.0 precedence, including pre-releases like 1.0.0-rc.1', 'Says which part differs: major, minor, patch or pre-release',
      'Sorts a whole list of versions from oldest to newest', 'Strict mode, or relaxed mode that accepts v1.2 and leading zeros']
  };

  const NUM = /^(0|[1-9]\d*)$/;
  const IDENT = /^[0-9A-Za-z-]+$/;

  /** Parse a version. Relaxed mode allows a leading "v"/"=", missing minor/patch and leading zeros. */
  function parse(text, strict) {
    const raw = String(text === undefined || text === null ? '' : text).trim();
    if (!raw) L.fail('Enter a version, like 1.4.2.');
    if (raw.length > 256) L.fail('That version is too long.');
    let s = strict ? raw : raw.replace(/^[vV=]\s*/, '');
    let build = '';
    const plus = s.indexOf('+');
    if (plus >= 0) { build = s.slice(plus + 1); s = s.slice(0, plus); if (!build || build.split('.').some(x => !IDENT.test(x))) L.fail(`"${raw}" has invalid build metadata after "+".`); }
    let pre = [];
    const dash = s.indexOf('-');
    if (dash >= 0) {
      const p = s.slice(dash + 1); s = s.slice(0, dash);
      pre = p.split('.');
      if (!p || pre.some(x => !IDENT.test(x))) L.fail(`"${raw}" has an invalid pre-release part after "-".`);
      if (pre.some(x => /^\d+$/.test(x) && !NUM.test(x))) {
        if (strict) L.fail(`"${raw}": numeric pre-release parts must not have leading zeros.`);
        pre = pre.map(x => /^\d+$/.test(x) ? x.replace(/^0+(?=\d)/, '') : x);
      }
    }
    const core = s.split('.');
    if (strict && core.length !== 3) L.fail(`"${raw}" is not MAJOR.MINOR.PATCH (strict SemVer needs exactly three numbers).`);
    if (core.length < 1 || core.length > 3 || core.some(x => !/^\d+$/.test(x))) L.fail(`"${raw}" is not a version like 1.4.2 (numbers separated by dots).`);
    if (strict && core.some(x => !NUM.test(x))) L.fail(`"${raw}": version numbers must not have leading zeros in strict mode.`);
    const nums = core.map(x => x.replace(/^0+(?=\d)/, ''));
    while (nums.length < 3) nums.push('0');
    return { raw, major: nums[0], minor: nums[1], patch: nums[2], pre, build, norm: nums.join('.') + (pre.length ? '-' + pre.join('.') : '') + (build ? '+' + build : '') };
  }

  /** Compare two digit strings without leading zeros (any length). */
  function cmpNum(a, b) { return a.length !== b.length ? Math.sign(a.length - b.length) : a < b ? -1 : a > b ? 1 : 0; }

  /** SemVer 2.0.0 section 11 precedence. Returns {order, part}. */
  function compare(a, b) {
    for (const part of ['major', 'minor', 'patch']) {
      const c = cmpNum(a[part], b[part]);
      if (c) return { order: c, part };
    }
    if (!a.pre.length && !b.pre.length) return { order: 0, part: a.build !== b.build ? 'build' : 'none' };
    if (!a.pre.length) return { order: 1, part: 'pre-release' };
    if (!b.pre.length) return { order: -1, part: 'pre-release' };
    for (let i = 0; i < Math.max(a.pre.length, b.pre.length); i++) {
      const x = a.pre[i], y = b.pre[i];
      if (x === undefined) return { order: -1, part: 'pre-release' };
      if (y === undefined) return { order: 1, part: 'pre-release' };
      const xn = /^\d+$/.test(x), yn = /^\d+$/.test(y);
      let c;
      if (xn && yn) c = cmpNum(x, y);
      else if (xn) c = -1;
      else if (yn) c = 1;
      else c = x < y ? -1 : x > y ? 1 : 0; // ASCII order
      if (c) return { order: c, part: 'pre-release' };
    }
    return { order: 0, part: a.build !== b.build ? 'build' : 'none' };
  }

  const PART = { major: 'major version (breaking changes)', minor: 'minor version (new features)', patch: 'patch version (bug fixes)', 'pre-release': 'pre-release tag' };

  const spec = {
    inputs: [
      { id: 'a', label: 'Version A', type: 'text', value: '2.10.0' },
      { id: 'b', label: 'Version B', type: 'text', value: '2.9.12' },
      { id: 'list', label: 'More versions to sort (optional, one per line or comma separated)', type: 'textarea', value: '1.0.0-beta.11\n1.0.0\n1.0.0-rc.1\n1.0.0-alpha\n1.0.0-beta.2\n0.9.7' },
      { id: 'strict', label: 'Strict SemVer 2.0.0 (no "v" prefix, exactly three numbers)', type: 'checkbox', value: false }
    ],
    compute(v) {
      const strict = !!v.strict;
      const a = parse(v.a, strict), b = parse(v.b, strict);
      const c = compare(a, b);
      const verdict = c.order === 0 ? (c.part === 'build' ? 'Same precedence (only build metadata differs)' : 'Both versions are the same')
        : `${c.order > 0 ? a.raw : b.raw} is newer`;
      const items = [
        { label: 'Result', value: verdict, highlight: true },
        { label: 'Comparison', value: `${a.norm} ${c.order > 0 ? '>' : c.order < 0 ? '<' : '='} ${b.norm}` },
        { label: 'They differ in the', value: c.order === 0 ? (c.part === 'build' ? 'build metadata, which SemVer ignores for ordering' : 'nothing') : PART[c.part] }
      ];
      if (c.order !== 0 && c.part !== 'pre-release') {
        const newer = c.order > 0 ? a : b;
        if (newer.major === '0') items.push({ label: 'Note', value: 'Major version 0 is for early development: any change may break things.' });
        else if (c.part === 'major') items.push({ label: 'Upgrade risk', value: 'A major bump can break existing code; read the changelog.' });
      }
      let table;
      const listText = String(v.list === undefined || v.list === null ? '' : v.list).trim();
      if (listText) {
        const raw = listText.split(/[\n,]+/).map(s => s.trim()).filter(Boolean);
        if (raw.length > 1000) L.fail('Sort at most 1,000 versions at a time.');
        const parsed = raw.map(x => parse(x, strict));
        const sorted = parsed.map((p, i) => ({ p, i })).sort((x, y) => compare(x.p, y.p).order || x.i - y.i);
        items.push({ label: 'Newest in the list', value: sorted[sorted.length - 1].p.raw });
        table = { caption: 'Sorted from oldest to newest', columns: ['#', 'Version', 'Major', 'Minor', 'Patch', 'Pre-release'],
          rows: sorted.map((x, k) => [k + 1, x.p.raw, x.p.major, x.p.minor, x.p.patch, x.p.pre.join('.') || '—']) };
      }
      return { items, table, note: 'Order follows semver.org: numbers are compared as numbers (2.10.0 is newer than 2.9.12), a pre-release such as 1.0.0-rc.1 comes before 1.0.0, and build metadata after "+" is ignored.' };
    }
  };
  return { meta, spec, parse, compare };
});
