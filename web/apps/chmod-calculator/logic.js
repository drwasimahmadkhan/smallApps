(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'chmod-calculator', name: 'Chmod Calculator', tagline: 'Convert Unix permissions between symbolic and octal',
    features: ['755 ↔ rwxr-xr-x both ways', 'setuid, setgid and sticky bits', 'Ready-to-copy chmod command', 'Plain-English explanation'] };
  const WHO = ['Owner', 'Group', 'Others'];
  function fromOctal(text) {
    const s = String(text).trim();
    if (!/^[0-7]{3,4}$/.test(s)) L.fail('Octal permissions are 3 or 4 digits from 0 to 7, like 755 or 2775.');
    const d = s.padStart(4, '0').split('').map(Number);
    return { special: d[0], perms: d.slice(1) };
  }
  function fromSymbolic(text) {
    let s = String(text).trim();
    if (s.length === 10) s = s.slice(1); // drop file type like "-" or "d"
    if (!/^([r-][w-][xsS-]){2}[r-][w-][xtT-]$/.test(s)) L.fail('Symbolic permissions look like rwxr-xr-x (9 characters).');
    let special = 0;
    const perms = [0, 1, 2].map(i => {
      const t = s.slice(i * 3, i * 3 + 3);
      let n = (t[0] === 'r' ? 4 : 0) + (t[1] === 'w' ? 2 : 0);
      const x = t[2];
      if (x === 'x' || x === 's' || x === 't') n += 1;
      if (x === 's' || x === 'S') special |= i === 0 ? 4 : 2;
      if (x === 't' || x === 'T') special |= 1;
      return n;
    });
    return { special, perms };
  }
  function toSymbolic(p) {
    return p.perms.map((n, i) => {
      let x = n & 1 ? 'x' : '-';
      const sp = i === 0 ? 4 : i === 1 ? 2 : 1;
      if (p.special & sp) x = i === 2 ? (n & 1 ? 't' : 'T') : (n & 1 ? 's' : 'S');
      return (n & 4 ? 'r' : '-') + (n & 2 ? 'w' : '-') + x;
    }).join('');
  }
  function toOctal(p) { return (p.special ? String(p.special) : '') + p.perms.join(''); }
  function describe(n, folder) {
    const a = [];
    if (n & 4) a.push(folder ? 'list files' : 'read');
    if (n & 2) a.push(folder ? 'add, rename and delete files' : 'write');
    if (n & 1) a.push(folder ? 'enter the folder' : 'run it');
    return a.length ? a.join(', ') : 'nothing';
  }
  /** chmod's own symbolic form, e.g. u=rwx,g=rx,o=rx */
  function ugo(p) {
    return ['u', 'g', 'o'].map((who, i) => who + '=' + (p.perms[i] & 4 ? 'r' : '') + (p.perms[i] & 2 ? 'w' : '') + (p.perms[i] & 1 ? 'x' : '')).join(',');
  }
  const spec = {
    inputs: [
      { id: 'value', label: 'Permissions (octal like 755, or symbolic like rwxr-xr-x)', value: '755' },
      { id: 'file', label: 'File or folder name for the command', value: 'script.sh' },
      { id: 'kind', label: 'It is a', type: 'select', value: 'file', options: [{ value: 'file', label: 'File' }, { value: 'folder', label: 'Folder' }] }
    ],
    compute(v) {
      const s = String(v.value || '').trim();
      if (!s) L.fail('Enter permissions.');
      const p = /^[0-7]+$/.test(s) ? fromOctal(s) : fromSymbolic(s);
      const notes = [];
      if (p.special & 4) notes.push('setuid: runs as the file owner');
      if (p.special & 2) notes.push('setgid: runs as the group / new files inherit the group');
      if (p.special & 1) notes.push('sticky: only owners can delete files in this folder');
      if (p.perms[2] & 2) notes.push(v.kind === 'folder' ? 'Warning: everyone can add or delete files here.' : 'Warning: everyone can change this file.');
      const name = String(v.file || '').trim() || 'FILE';
      return {
        items: [{ label: 'Octal', value: toOctal(p), highlight: true }, { label: 'Symbolic', value: toSymbolic(p) },
          { label: 'Command', value: `chmod ${toOctal(p)} ${/[\s'"$]/.test(name) ? "'" + name.replace(/'/g, "'\\''") + "'" : name}` },
          { label: 'Same, in letters', value: ugo(p) }],
        table: { columns: ['Who', 'Can'], rows: p.perms.map((n, i) => [WHO[i], describe(n, v.kind === 'folder')]) },
        note: notes.join(' ')
      };
    }
  };
  return { meta, spec, fromOctal, fromSymbolic, toSymbolic, toOctal, ugo };
});
