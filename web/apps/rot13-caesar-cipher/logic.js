(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'rot13-caesar-cipher',
    name: 'ROT13 / Caesar Cipher',
    tagline: 'Classic ciphers for puzzles and teaching',
    features: ['Caesar shift to encode or decode with any key', 'ROT13, ROT47 and Atbash',
      'Crack a Caesar message: all 25 shifts ranked by how English they look', 'Keeps capitals, digits, spaces and punctuation']
  };

  // English letter frequencies (%), standard table, used to rank brute-force guesses.
  const FREQ = [8.17, 1.49, 2.78, 4.25, 12.7, 2.23, 2.02, 6.09, 6.97, 0.15, 0.77, 4.03, 2.41, 6.75, 7.51, 1.93, 0.1, 5.99, 6.33, 9.06, 2.76, 0.98, 2.36, 0.15, 1.97, 0.07];

  function shiftChar(ch, k) {
    const c = ch.charCodeAt(0);
    if (c >= 65 && c <= 90) return String.fromCharCode((c - 65 + k + 26) % 26 + 65);
    if (c >= 97 && c <= 122) return String.fromCharCode((c - 97 + k + 26) % 26 + 97);
    return ch;
  }
  function caesar(text, shift) {
    const k = ((Math.trunc(shift) % 26) + 26) % 26;
    return String(text).replace(/[A-Za-z]/g, ch => shiftChar(ch, k));
  }
  function rot47(text) {
    return String(text).replace(/[!-~]/g, ch => String.fromCharCode(33 + (ch.charCodeAt(0) - 33 + 47) % 94));
  }
  function atbash(text) {
    return String(text).replace(/[A-Za-z]/g, ch => {
      const c = ch.charCodeAt(0), base = c <= 90 ? 65 : 97;
      return String.fromCharCode(base + 25 - (c - base));
    });
  }

  /** Chi-squared distance from English letter frequencies; lower looks more like English. */
  function englishScore(text) {
    const counts = new Array(26).fill(0);
    let n = 0;
    for (const ch of String(text).toLowerCase()) { const c = ch.charCodeAt(0) - 97; if (c >= 0 && c < 26) { counts[c]++; n++; } }
    if (!n) return Infinity;
    return counts.reduce((a, o, i) => { const e = FREQ[i] / 100 * n; return a + (o - e) * (o - e) / e; }, 0);
  }

  /** Every decoding shift 1..25, best English guess first. */
  function crack(text) {
    return Array.from({ length: 25 }, (_, i) => {
      const plain = caesar(text, -(i + 1));
      return { key: i + 1, plain, score: englishScore(plain) };
    }).sort((a, b) => a.score - b.score || a.key - b.key);
  }

  const spec = {
    inputs: [
      { id: 'text', label: 'Text', type: 'textarea', value: 'Meet me at the old gate at noon.', wide: true },
      { id: 'cipher', label: 'Cipher', type: 'select', value: 'caesar', options: [
        { value: 'caesar', label: 'Caesar shift' }, { value: 'rot13', label: 'ROT13 (shift 13, same both ways)' },
        { value: 'rot47', label: 'ROT47 (letters, digits and symbols)' }, { value: 'atbash', label: 'Atbash (A↔Z, B↔Y…)' },
        { value: 'crack', label: 'Crack a Caesar message (try every shift)' }] },
      { id: 'shift', label: 'Shift (Caesar only)', type: 'number', value: '3' },
      { id: 'mode', label: 'Caesar direction', type: 'select', value: 'encode', options: [{ value: 'encode', label: 'Encode (shift forward)' }, { value: 'decode', label: 'Decode (shift back)' }] }
    ],
    compute(v) {
      const text = String(v.text === undefined ? '' : v.text);
      if (!text.trim()) L.fail('Type some text to encode or decode.');
      if (text.length > 200000) L.fail('Keep the text under 200,000 characters.');
      const letters = (text.match(/[A-Za-z]/g) || []).length;
      let out, items, table;
      switch (v.cipher) {
        case 'caesar': {
          const s = L.num(v.shift, 'Shift', { integer: true, min: -1000, max: 1000 });
          const k = v.mode === 'decode' ? -s : v.mode === 'encode' ? s : L.fail('Choose encode or decode.');
          out = caesar(text, k);
          const eff = ((k % 26) + 26) % 26;
          items = [{ label: 'Result', value: out.length > 200 ? out.slice(0, 200) + '…' : out },
            { label: 'Effective shift', value: `${eff} (A → ${String.fromCharCode(65 + eff)})` },
            { label: 'To undo it', value: `shift by ${(26 - eff) % 26}, or decode with ${s}` }];
          if (eff === 0) items.push({ label: 'Note', value: 'A shift that is a multiple of 26 leaves the text unchanged' });
          break;
        }
        case 'rot13': out = caesar(text, 13); items = [{ label: 'Result', value: out }, { label: 'To undo it', value: 'apply ROT13 again' }]; break;
        case 'rot47': out = rot47(text); items = [{ label: 'Result', value: out }, { label: 'To undo it', value: 'apply ROT47 again' }]; break;
        case 'atbash': out = atbash(text); items = [{ label: 'Result', value: out }, { label: 'To undo it', value: 'apply Atbash again' }]; break;
        case 'crack': {
          if (letters < 1) L.fail('There are no letters A–Z to crack.');
          const all = crack(text);
          out = all[0].plain;
          items = [{ label: 'Most likely message', value: out.length > 200 ? out.slice(0, 200) + '…' : out },
            { label: 'Most likely key', value: `shift ${all[0].key}` },
            { label: 'Confidence', value: letters < 20 ? 'Low: short texts are hard to judge, check the table' : 'Good, ranked by English letter frequency' }];
          table = { caption: 'Every shift, most English-looking first', columns: ['Key', 'Decoded text'], rows: all.map(a => [a.key, a.plain.length > 120 ? a.plain.slice(0, 120) + '…' : a.plain]) };
          break;
        }
        default: L.fail('Choose a cipher.');
      }
      items.push({ label: 'Letters changed', value: String(v.cipher === 'rot47' ? (text.match(/[!-~]/g) || []).length : letters) });
      return { items, text: out, table, note: 'These ciphers are for puzzles and teaching only; they do not protect secrets.' };
    }
  };
  return { meta, spec, caesar, rot47, atbash, crack, englishScore };
});
