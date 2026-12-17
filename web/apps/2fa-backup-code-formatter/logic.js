(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: '2fa-backup-code-formatter', name: '2FA Backup Code Formatter', tagline: 'Organise backup codes to print',
    features: ['Paste backup codes in any layout: one per line, numbered, comma or tab separated, with spaces or hyphens inside',
      'Cleans, numbers and groups each code (1234 5678) so it is easy to read and type', 'Marks codes you have already used and counts what is left',
      'Printable sheet in one or two columns with the service, account and date; nothing leaves your device'] };

  const GROUPS = { auto: 'Automatic', '3': 'Groups of 3', '4': 'Groups of 4', '5': 'Groups of 5', none: 'No spaces' };
  const MAX = 100;
  const str = x => String(x === undefined || x === null ? '' : x).trim();

  /** Codes from pasted text: split on new lines, commas, semicolons, tabs or 2+ spaces; numbering, spaces and hyphens removed. */
  function parseCodes(text) {
    const codes = [];
    L.lines(text).forEach((raw, i) => {
      const line = raw.replace(/^\s*(?:[-*•]\s+|\d{1,3}[.)]\s+)/, '');
      line.split(/[,;\t]|\s{2,}/).forEach(part => {
        const t = part.replace(/^\s*\d{1,3}[.)]\s+/, '').replace(/[\s-]/g, '');
        if (!t) return;
        if (!/^[A-Za-z0-9]+$/.test(t)) L.fail(`Line ${i + 1}: "${part.trim()}" is not a backup code. Codes use only letters and digits.`);
        if (t.length < 4 || t.length > 32) L.fail(`Line ${i + 1}: "${part.trim()}" has ${t.length} characters; backup codes have 4 to 32.`);
        codes.push(t);
      });
    });
    return codes;
  }

  function groupSize(choice, len) {
    if (choice === 'none') return 0;
    if (choice !== 'auto') return Number(choice);
    if (len % 4 === 0) return 4;
    if (len % 5 === 0) return 5;
    if (len % 3 === 0) return 3;
    return 0;
  }
  const grouped = (code, g) => (g ? code.match(new RegExp('.{1,' + g + '}', 'g')).join(' ') : code);

  /** Used codes: item numbers (3, 5-7) or the codes themselves. */
  function parseUsed(text, codes) {
    const used = new Set();
    const keyOf = c => c.toLowerCase();
    const index = new Map(codes.map((c, i) => [keyOf(c), i + 1]));
    for (const part of str(text).split(/[,;\n]+/).map(s => s.trim()).filter(Boolean)) {
      const r = /^(\d{1,3})(?:\s*-\s*(\d{1,3}))?$/.exec(part);
      if (r && Number(r[1]) <= codes.length && (r[2] === undefined || Number(r[2]) <= codes.length)) {
        const a = Number(r[1]), b = r[2] === undefined ? a : Number(r[2]);
        if (a < 1 || b < a) L.fail(`Used codes: "${part}" is not a valid number or range.`);
        for (let k = a; k <= b; k++) used.add(k);
        continue;
      }
      const c = part.replace(/[\s-]/g, '');
      if (index.has(keyOf(c))) { used.add(index.get(keyOf(c))); continue; }
      L.fail(`Used codes: "${part}" is not one of your codes or a code number from 1 to ${codes.length}.`);
    }
    return used;
  }

  const spec = {
    inputs: [
      { id: 'codes', label: 'Backup codes (paste them as the site shows them)', type: 'textarea', rows: 8, wide: true,
        value: '1. 4829 1735\n2. 9046 2281\n3. 3317 6420\n4. 7754 0198\n5. 2063 5579\n6. 6191 8832\n7. 5528 3046\n8. 8810 7263\n9. 1375 9904\n10. 0642 4417' },
      { id: 'service', label: 'Service', type: 'text', value: 'Google' },
      { id: 'account', label: 'Account (optional)', type: 'text', value: '' },
      { id: 'used', label: 'Codes already used (numbers like 2, 5 or the codes)', type: 'text', value: '' },
      { id: 'group', label: 'Show codes in', type: 'select', value: 'auto', options: Object.keys(GROUPS).map(k => ({ value: k, label: GROUPS[k] })) },
      { id: 'columns', label: 'Columns on the printed sheet', type: 'select', value: '2', options: [{ value: '1', label: '1' }, { value: '2', label: '2' }] },
      { id: 'date', label: 'Date the codes were made (blank = today)', type: 'date', value: '' }
    ],
    compute(v) {
      L.choice(GROUPS, v.group || 'auto', 'grouping');
      const cols = L.choice({ 1: 1, 2: 2 }, String(v.columns || '2'), 'number of columns');
      const service = str(v.service) || 'Backup codes';
      const account = str(v.account);
      if (service.length > 60 || account.length > 100) L.fail('Keep the service under 60 and the account under 100 characters.');
      const date = L.formatDate(L.parseDate(str(v.date) || L.todayISO(), 'the date'));
      const all = parseCodes(v.codes);
      if (!all.length) L.fail('Paste at least one backup code.');
      const codes = [], dups = [];
      for (const c of all) (codes.some(x => x.toLowerCase() === c.toLowerCase()) ? dups : codes).push(c);
      if (codes.length > MAX) L.fail(`That is ${codes.length} codes; a backup sheet holds at most ${MAX}.`);
      const used = parseUsed(v.used, codes);
      const lens = codes.map(c => c.length);
      const mode = lens.slice().sort((a, b) => lens.filter(x => x === b).length - lens.filter(x => x === a).length || a - b)[0];
      const odd = codes.map((c, i) => [i + 1, c]).filter(([, c]) => c.length !== mode);
      const g = groupSize(v.group || 'auto', mode);
      const w = String(codes.length).length;
      const cells = codes.map((c, i) => `[${used.has(i + 1) ? 'x' : ' '}] ${String(i + 1).padStart(w, '0')}  ${grouped(c, g)}${used.has(i + 1) ? ' (used)' : ''}`);
      const width = Math.max(...cells.map(s => s.length));
      const rows = cols === 2 ? Math.ceil(cells.length / 2) : cells.length;
      const body = [];
      for (let r = 0; r < rows; r++) body.push(cols === 2 && cells[r + rows] ? cells[r].padEnd(width + 4) + cells[r + rows] : cells[r]);
      const head = [`BACKUP CODES: ${service}`];
      if (account) head.push(`Account: ${account}`);
      head.push(`Made: ${date}`, 'Each code works only once. Tick it off when you use it.', '');
      const warnings = [];
      if (dups.length) warnings.push(`${dups.length} duplicate${dups.length === 1 ? '' : 's'} removed`);
      if (odd.length) warnings.push(`code${odd.length === 1 ? '' : 's'} ${odd.map(o => o[0]).join(', ')} ${odd.length === 1 ? 'has' : 'have'} a different length from the rest (${mode}): check for two codes on one line or a missing character`);
      return {
        items: [
          { label: 'Codes', value: String(codes.length) },
          { label: 'Still unused', value: `${codes.length - used.size} of ${codes.length}`, highlight: codes.length - used.size <= 2 },
          { label: 'Code length', value: `${mode} characters${g ? `, shown in groups of ${g}` : ''}` },
          { label: 'Check', value: warnings.length ? warnings.join('; ') : 'All codes look alike' }
        ],
        text: head.concat(body, ['', 'Keep this sheet somewhere safe and private, away from your phone. Make new codes when only a few are left.']).join('\n'),
        table: { caption: 'Your codes', columns: ['#', 'Code', 'Used'], rows: codes.map((c, i) => [String(i + 1), grouped(c, g), used.has(i + 1) ? 'Yes' : 'No']) },
        note: (codes.length - used.size <= 2 ? 'Only a few codes are left: make a fresh set in your account\'s security settings. ' : '') +
          'Everything stays in this browser, but the codes are saved in its storage for next time: press Reset when you have printed them on a shared computer.'
      };
    }
  };
  return { meta, spec, parseCodes, parseUsed, groupSize };
});
