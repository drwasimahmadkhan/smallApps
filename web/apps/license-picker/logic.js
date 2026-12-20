(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'license-picker', name: 'License Picker', tagline: 'Choose an open-source license by your needs',
    features: ['Answer four questions, get one recommended license and why', 'Compares MIT, BSD, Apache-2.0, MPL-2.0, LGPL, GPL, AGPL and the Unlicense side by side',
      'Full MIT license text with your name and year, or the SPDX header line for any choice', 'Plain-language notes, not legal advice'] };

  // Facts as summarised by choosealicense.com and the licenses themselves.
  const LICENSES = {
    'MIT': { name: 'MIT License', kind: 'Permissive', closed: 'Yes', share: 'No', patent: 'No explicit grant', network: 'No', notice: 'Keep copyright and license text' },
    'BSD-2-Clause': { name: 'BSD 2-Clause "Simplified" License', kind: 'Permissive', closed: 'Yes', share: 'No', patent: 'No explicit grant', network: 'No', notice: 'Keep copyright and license text' },
    'BSD-3-Clause': { name: 'BSD 3-Clause "New" License', kind: 'Permissive', closed: 'Yes', share: 'No', patent: 'No explicit grant', network: 'No', notice: 'Keep notice; no use of your name to endorse' },
    'Apache-2.0': { name: 'Apache License 2.0', kind: 'Permissive', closed: 'Yes', share: 'No (but changed files must say so)', patent: 'Yes', network: 'No', notice: 'Keep license and NOTICE file; state changes' },
    'MPL-2.0': { name: 'Mozilla Public License 2.0', kind: 'Weak copyleft (per file)', closed: 'Yes, in a larger work', share: 'Changed MPL files', patent: 'Yes', network: 'No', notice: 'Keep license; source of MPL files' },
    'LGPL-3.0-or-later': { name: 'GNU Lesser GPL v3', kind: 'Weak copyleft (library)', closed: 'Yes, by linking', share: 'Changes to the library', patent: 'Yes', network: 'No', notice: 'Keep license; allow relinking' },
    'GPL-3.0-or-later': { name: 'GNU GPL v3', kind: 'Strong copyleft', closed: 'No', share: 'Whole program when distributed', patent: 'Yes', network: 'No', notice: 'Keep license; give source' },
    'AGPL-3.0-or-later': { name: 'GNU Affero GPL v3', kind: 'Strong copyleft + network', closed: 'No', share: 'Whole program, also when offered over a network', patent: 'Yes', network: 'Yes', notice: 'Keep license; give source to network users' },
    'Unlicense': { name: 'The Unlicense', kind: 'Public domain dedication', closed: 'Yes', share: 'No', patent: 'No explicit grant', network: 'No', notice: 'None required' }
  };

  const Q = {
    reuse: { label: 'If someone builds on your code, must they share their changes?', options: {
      none: 'No conditions at all, not even credit (public domain)', no: 'No, they only keep my copyright notice', file: 'Only changes to my own files',
      library: 'Only changes to my library; apps that use it can stay closed', all: 'Yes, any program that includes my code must be open too' } },
    patent: { label: 'Do you want an explicit patent licence and patent-retaliation clause?', options: { no: 'Not important', yes: 'Yes (common in company-backed projects)' } },
    network: { label: 'Should running your code as a web service count as sharing it?', options: { no: 'No', yes: 'Yes, users of a hosted version must get the source' } },
    style: { label: 'For a permissive license, which do you prefer?', options: { short: 'Shortest and best known', endorse: 'Also forbid using my name to promote their product' } }
  };

  function pick(a) {
    for (const k of Object.keys(Q)) if (!Object.hasOwn(Q[k].options, a[k])) L.fail(`Choose an answer for: ${Q[k].label}`);
    const why = [];
    let id;
    if (a.reuse === 'none') { id = 'Unlicense'; why.push('you want no conditions at all, so a public-domain dedication fits'); }
    else if (a.reuse === 'no') {
      if (a.patent === 'yes') { id = 'Apache-2.0'; why.push('permissive, with an explicit patent licence and a clause that ends it for anyone who sues over patents'); }
      else if (a.style === 'endorse') { id = 'BSD-3-Clause'; why.push('permissive, and its third clause stops others using your name to endorse their product'); }
      else { id = 'MIT'; why.push('the shortest, most widely used permissive license'); }
      if (a.network === 'yes') why.push('a permissive license cannot require hosted versions to share source; choose "Yes, any program" for that');
    } else if (a.reuse === 'file') { id = 'MPL-2.0'; why.push('copyleft only at file level: changed MPL files stay open, the rest of a larger work can be closed'); }
    else if (a.reuse === 'library') { id = 'LGPL-3.0-or-later'; why.push('changes to your library must be shared, but programs that only link to it can keep their own license'); }
    else if (a.network === 'yes') { id = 'AGPL-3.0-or-later'; why.push('strong copyleft that also covers software offered over a network (SaaS)'); }
    else { id = 'GPL-3.0-or-later'; why.push('strong copyleft: anyone who distributes your code or a program built on it must share the source'); }
    if (a.patent === 'yes' && LICENSES[id].patent !== 'Yes') why.push('note: this license has no explicit patent grant');
    if (a.patent === 'yes' && LICENSES[id].patent === 'Yes' && id !== 'Apache-2.0') why.push('it also includes an explicit patent licence');
    return { id, why };
  }

  const MIT_BODY = `Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
`;

  function licenseText(id, holder, year) {
    const header = id === 'Unlicense' ? `SPDX-License-Identifier: ${id}` : `SPDX-License-Identifier: ${id}\nCopyright (c) ${year} ${holder}`;
    if (id === 'MIT') return `MIT License\n\nCopyright (c) ${year} ${holder}\n\n${MIT_BODY}\n---\nPut this at the top of each source file (optional):\n${header}\n`;
    return `${LICENSES[id].name} (${id})\n\nPut this at the top of each source file:\n${header}\n\nSave the full official text as LICENSE in your project root.\nOfficial text: https://spdx.org/licenses/${id}.html\n`;
  }

  const sel = k => ({ id: k, label: Q[k].label, type: 'select', value: { reuse: 'no', patent: 'no', network: 'no', style: 'short' }[k], options: Object.keys(Q[k].options).map(o => ({ value: o, label: Q[k].options[o] })) });
  const spec = {
    inputs: [sel('reuse'), sel('patent'), sel('network'), sel('style'),
      { id: 'holder', label: 'Copyright holder (your name or organisation)', type: 'text', value: 'Ayesha Khan' },
      { id: 'year', label: 'Year', type: 'number', value: '2026' }],
    compute(v) {
      const holder = String(v.holder || '').trim().replace(/\s+/g, ' ');
      if (!holder) L.fail('Enter the copyright holder (your name or organisation).');
      if (holder.length > 120) L.fail('Keep the copyright holder under 120 characters.');
      const yearText = String(v.year === undefined ? '' : v.year).trim();
      if (!/^\d{4}$/.test(yearText)) L.fail('Enter the year as four digits, like 2026.');
      const year = L.num(yearText, 'Year', { integer: true, min: 1970, max: 2100 });
      const p = pick(v);
      const lic = LICENSES[p.id];
      return {
        items: [{ label: 'Recommended', value: `${lic.name} (${p.id})` }, { label: 'Why', value: p.why.join('; ') + '.' },
          { label: 'Others may use it in closed-source products', value: lic.closed }, { label: 'Changes they must share', value: lic.share }, { label: 'Explicit patent grant', value: lic.patent }],
        text: licenseText(p.id, holder, year), filename: p.id === 'MIT' ? 'LICENSE' : 'license-header.txt',
        table: { caption: 'All options compared', columns: ['License (SPDX)', 'Kind', 'Closed-source use', 'Must share changes', 'Patent grant', 'Network use counts', 'You must keep'],
          rows: Object.keys(LICENSES).map(k => { const x = LICENSES[k]; return [(k === p.id ? '► ' : '') + k, x.kind, x.closed, x.share, x.patent, x.network, x.notice]; }) },
        note: 'A plain-language summary, not legal advice. If your project depends on GPL-2.0-only code or your employer has a policy, check compatibility before you choose.'
      };
    }
  };
  return { meta, spec, pick, licenseText, LICENSES };
});
