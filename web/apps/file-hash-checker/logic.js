(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'file-hash-checker', name: 'File Hash Checker', tagline: "Verify a download's SHA-256",
    features: ['Gives the exact command to get a file\'s SHA-256 on Windows (certutil, PowerShell), macOS and Linux',
      'Paste that command\'s output as it is: the hash is found in certutil, Get-FileHash, sha256sum and shasum output',
      'Paste the published hash or a whole SHA256SUMS list (or open the list file) and the right line is picked by file name',
      'Says clearly whether they match, and if not, where they first differ or which other file the hash belongs to'] };

  const ALGOS = { 32: 'MD5', 40: 'SHA-1', 64: 'SHA-256', 96: 'SHA-384', 128: 'SHA-512' };
  const OS = { windows: 'Windows', mac: 'macOS', linux: 'Linux' };
  const str = x => String(x === undefined || x === null ? '' : x);

  /** The file name written on the same line as a hash, or '' if there is only a label such as "SHA256:". */
  function nameBeside(line, hex) {
    const at = line.indexOf(hex);
    const before = line.slice(0, at).trim(), after = line.slice(at + hex.length).trim();
    const bsd = /^[\w/-]+\s*\((.+)\)\s*=$/.exec(before); // SHA256 (name) = hash
    if (bsd) return bsd[1];
    const label = '\\(?(?:sha(?:2-|-)?(?:1|256|384|512)|md5)\\)?';
    const strip = s => s.replace(new RegExp(`^${label}(?=[\\s:=]|$)`, 'i'), '').replace(new RegExp(`(^|\\s)${label}[\\s:=]*$`, 'i'), '').replace(/^[\s*=:]+|[\s*=:]+$/g, '');
    const name = strip(after) || strip(before);
    return /^(hash|checksum|digest)$/i.test(name) ? '' : name;
  }

  /** Every hash in a block of text, with the file name written on the same line (or in a certutil "hash of NAME:" line). */
  function extractHashes(text) {
    const out = [];
    let pending = null;
    for (const raw of L.lines(text)) {
      const line = raw.trim();
      if (!line || line.startsWith('#')) continue;
      const of = /hash of (.+?):?\s*$/i.exec(line);
      if (of && !/[0-9a-f]{32,}/i.test(line)) { pending = of[1].trim(); continue; }
      let hex = null, name = '';
      const joined = line.replace(/[\s:]+/g, '');
      if (/^[0-9a-f]{2,8}([\s:]+[0-9a-f]{2,8})+$/i.test(line) && L.hasOwn(ALGOS, joined.length)) hex = joined;
      else {
        const runs = (line.match(/[0-9a-f]+/gi) || []).filter(r => L.hasOwn(ALGOS, r.length));
        if (runs.length) { hex = runs[0]; name = nameBeside(line, hex); }
      }
      if (!hex || !L.hasOwn(ALGOS, hex.length)) continue;
      if (!name) name = pending;
      pending = null;
      out.push({ hash: hex.toLowerCase(), name: name || null, algo: ALGOS[hex.length] });
    }
    return out;
  }

  const base = n => String(n || '').split(/[\\/]/).pop().toLowerCase();

  /** The command that prints a file's hash, with characters the shell would act on escaped in the file name. */
  function command(os, name, algo) {
    const file = name || 'your-file.zip';
    const shFile = file.replace(/[^\p{L}\p{N}._+,@%\/:=-]/gu, '\\$&');
    const a = algo.replace('-', '');
    if (os === 'windows') return [`Command Prompt:  certutil -hashfile "%USERPROFILE%\\Downloads\\${file}" ${algo === 'SHA-1' ? 'SHA1' : a}`,
      `PowerShell:      Get-FileHash "$HOME\\Downloads\\${file.replace(/[`$]/g, '`$&')}" -Algorithm ${a}`];
    const bits = algo === 'MD5' ? null : algo.split('-')[1] === '1' ? '1' : algo.split('-')[1];
    if (os === 'mac') return [`Terminal:  ${bits ? `shasum -a ${bits}` : 'md5'} ~/Downloads/${shFile}`];
    return [`Terminal:  ${bits ? `sha${bits}sum` : 'md5sum'} ~/Downloads/${shFile}`];
  }

  function firstDiff(a, b) { for (let i = 0; i < Math.min(a.length, b.length); i++) if (a[i] !== b[i]) return i; return -1; }

  const spec = {
    inputs: [
      { id: 'published', label: 'Published hash from the official download page (or the whole SHA256SUMS list)', type: 'textarea', rows: 4, wide: true,
        value: '267c74f90b4f14a2185e9e718063c0a65e8063af99c9cd4914ea6c5d8c478806  smallapps-setup-1.4.2.exe\n0bd203ba6c5c6f1323882be66d351e5f87ad2d02b59e6705642c8f1c75360c27  smallapps-portable-1.4.2.zip' },
      { id: 'sumsFile', label: 'Or open the checksum list file (.sha256, SHA256SUMS)', type: 'file', accept: '.sha256,.sha256sum,.txt,.sums,.md5,.sha1,.sha512,text/plain' },
      { id: 'name', label: 'Name of the file you downloaded', type: 'text', value: 'smallapps-setup-1.4.2.exe' },
      { id: 'os', label: 'Your computer', type: 'select', value: 'windows', options: Object.keys(OS).map(k => ({ value: k, label: OS[k] })) },
      { id: 'mine', label: 'Hash of your file (paste the command\'s output here)', type: 'textarea', rows: 4, wide: true,
        value: 'SHA256 hash of C:\\Users\\Ali\\Downloads\\smallapps-setup-1.4.2.exe:\n267c74f90b4f14a2185e9e718063c0a65e8063af99c9cd4914ea6c5d8c478806\nCertUtil: -hashfile command completed successfully.' }
    ],
    compute(v) {
      L.choice(OS, v.os || 'windows', 'computer');
      const pubText = str(v.published) + '\n' + str(v.sumsFile);
      if (pubText.length > 2000000) L.fail('The checksum list is too long: open only the list for this download.');
      const list = extractHashes(pubText);
      const name = str(v.name).trim();
      const nameKey = base(name);
      let wanted = list;
      if (nameKey && list.length > 1) wanted = list.filter(e => e.name && base(e.name) === nameKey);
      const algo = (wanted[0] || list[0] || { algo: 'SHA-256' }).algo;
      const cmd = command(v.os || 'windows', name.split(/[\\/]/).pop(), algo);
      const steps = [`1. Get your file's ${algo} on ${OS[v.os || 'windows']}:`, ...cmd.map(c => '   ' + c), '2. Paste what it prints into "Hash of your file".'].join('\n');
      if (!list.length) L.fail('No hash found in the published text. Paste the SHA-256 shown on the official download page (64 letters and digits).');
      if (list.length > 1 && nameKey && !wanted.length) L.fail(`The list has ${list.length} files but none is called "${name.split(/[\\/]/).pop()}". Check the file name, or clear it to search the whole list.`);
      const mineList = extractHashes(str(v.mine));
      const distinct = [...new Set(mineList.map(m => m.hash))];
      if (!distinct.length) {
        return { items: [{ label: 'Result', value: 'Waiting for your file\'s hash' }, { label: 'Published', value: `${list.length} hash${list.length === 1 ? '' : 'es'} (${algo})` }, { label: 'Next step', value: 'Run the command below and paste its output' }], text: steps,
          note: 'Hashes are compared on this device; nothing is uploaded.' };
      }
      if (distinct.length > 1) L.fail('Your pasted output holds more than one hash: paste only the result for the file you downloaded.');
      const mine = distinct[0];
      const target = wanted.length === 1 ? wanted[0] : null;
      const hit = list.find(e => e.hash === mine);
      let result, detail;
      if (target && target.hash === mine) { result = 'MATCH: your file is exactly the one published'; detail = 'It was not damaged or swapped on the way. A hash cannot tell whether the publisher\'s own file is safe, so download only from sites you trust.'; }
      else if (!target && hit) { result = 'MATCH' + (hit.name ? `: it is ${hit.name} in the list` : ''); detail = 'Your hash appears in the published list.'; }
      else if (hit) { result = `NO MATCH for ${target.name || 'this file'}`; detail = `Your hash belongs to ${hit.name || 'another entry'} in the list: you may have downloaded a different file.`; }
      else if (target && target.hash.length !== mine.length) { result = 'NO MATCH: different kinds of hash'; detail = `Yours is ${ALGOS[mine.length]}, the published one is ${target.algo}. Run the command for ${target.algo}.`; }
      else if (target) {
        const at = firstDiff(mine, target.hash);
        const diff = [...mine].filter((c, i) => c !== target.hash[i]).length;
        result = 'NO MATCH: do not open this file';
        detail = `${diff} of ${mine.length} characters differ, first at character ${at + 1}. Download it again from the official site; if it still differs, the file may be damaged or tampered with.`;
      } else { result = 'NO MATCH: your hash is not in the published list'; detail = 'Download the file again from the official site and check once more.'; }
      return {
        items: [
          { label: 'Result', value: result, highlight: true },
          { label: 'What it means', value: detail },
          { label: 'Your hash', value: `${mine} (${ALGOS[mine.length]})` },
          { label: 'Published hash', value: target ? target.hash : `${list.length} entries in the list` }
        ],
        table: list.length > 1 ? { caption: 'Published list', columns: ['File', 'Hash', 'Same as yours'], rows: list.map(e => [e.name || '—', e.hash, e.hash === mine ? 'Yes' : 'No']) } : undefined,
        text: steps,
        note: 'This page cannot read the file itself (it only reads text files), so it compares the hash your computer worked out. Take the published hash from the official https download page, not from a mirror or a message. Upper or lower case and spaces do not matter.'
      };
    }
  };
  return { meta, spec, extractHashes, command };
});
