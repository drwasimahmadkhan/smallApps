(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'secure-note-shredder', name: 'Secure Note Shredder', tagline: 'Make text unreadable before sharing',
    features: ['Finds and blanks out CNIC numbers, mobile and landline numbers, emails, bank card numbers (Luhn-checked) and IBANs',
      'Blanks out names or words you list, in English or Urdu', 'Optionally hides every other long number (amounts, account numbers, order IDs)',
      'Choose [CNIC]-style labels or solid blocks, and keep the last 4 digits if the other person needs a reference',
      'One-way: the hidden parts are removed, not encrypted, so nothing can bring them back', 'Your text is never saved in the browser'] };

  const STYLES = { label: 'Labels like [CNIC] and [PHONE]', blocks: 'Solid blocks ██████', stars: 'Stars ******' };
  const NAMES = { iban: 'IBAN / account', card: 'Bank card', cnic: 'CNIC', phone: 'Phone', email: 'Email', word: 'Listed word', number: 'Other number' };
  const MAX_TEXT = 200000;
  const on = x => x === true || x === 'true' || x === 'on';
  const digitsOf = s => s.replace(/\D/g, '');

  /** Luhn check used by every bank card number. */
  function luhn(d) {
    let total = 0;
    for (let i = 0; i < d.length; i++) {
      let x = +d[d.length - 1 - i];
      if (i % 2 === 1) { x *= 2; if (x > 9) x -= 9; }
      total += x;
    }
    return total % 10 === 0;
  }

  /** IBAN check: move the first 4 characters to the end, letters to numbers (A=10), remainder mod 97 must be 1. */
  function ibanValid(raw) {
    const s = raw.replace(/\s/g, '').toUpperCase();
    if (s.length < 15 || s.length > 34) return false;
    const r = s.slice(4) + s.slice(0, 4);
    let m = 0;
    for (const c of r) {
      const v = /[0-9]/.test(c) ? c : String(c.charCodeAt(0) - 55);
      for (const d of v) m = (m * 10 + +d) % 97;
    }
    return m === 1;
  }

  // Each finder: [type, regex, keep(match) -> bool]. Run in this order; what an earlier one hides is not seen again.
  const FINDERS = [
    ['iban', /\b[A-Z]{2}\d{2}(?:[A-Z0-9]{11,30}|(?: [A-Z0-9]{4}){2,7}(?: [A-Z0-9]{1,4})?)\b/g, m => ibanValid(m)],
    ['cnic', /(?<![\d-])\d{5}-\d{7}-\d(?![\d-])/g, () => true],
    ['cnic', /(?<!\d)[1-7]\d{12}(?!\d)/g, () => true],
    ['email', /[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}/g, () => true],
    ['phone', /(?<![\w+])(?:(?:\+|00)92[ -]?|0)3\d{2}[ -]?\d{7}(?!\d)/g, () => true],
    ['phone', /(?<![\w+])(?:\+|00)\d[\d -]{6,16}\d(?!\d)/g, m => { const n = digitsOf(m).length; return n >= 8 && n <= 15; }],
    ['phone', /(?<!\d)0\d{2,4}[ -]\d{6,8}(?!\d)/g, () => true],
    ['card', /(?<![\d-])\d(?:[ -]?\d){12,18}(?![\d-])/g, m => luhn(digitsOf(m))]
  ];

  function mask(type, original, style, keep4) {
    const d = digitsOf(original);
    const tail = keep4 && type !== 'email' && type !== 'word' && d.length >= 8 ? d.slice(-4) : '';
    if (style === 'label') return '[' + (type === 'word' ? 'HIDDEN' : type === 'number' ? 'NUMBER' : type.toUpperCase()) + (tail ? ' …' + tail : '') + ']';
    const ch = style === 'blocks' ? '█' : '*';
    return ch.repeat(6) + tail; // a fixed length, so the hidden part's length is not given away
  }

  function shred(text, opts) {
    const found = [];
    // Hidden parts become private-use placeholders so later finders cannot touch them or the kept digits.
    const token = i => '\uE000' + String.fromCharCode(0xE100 + (i >> 8)) + String.fromCharCode(0xE100 + (i & 255)) + '\uE001';
    let s = text;
    const hide = (type, re, keep) => {
      s = s.replace(re, m => {
        if (!keep(m)) return m;
        if (found.length >= 65000) L.fail('Too many items to hide in one go; split the text into smaller parts.');
        found.push({ type, text: mask(type, m, opts.style, opts.keep4) });
        return token(found.length - 1);
      });
    };
    for (const [type, re, keep] of FINDERS) if (opts.types[type]) hide(type, re, keep);
    if (opts.words.length) {
      const alt = opts.words.slice().sort((a, b) => b.length - a.length).map(w => w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&').replace(/\s+/g, '\\s+')).join('|');
      hide('word', new RegExp('(?<![\\p{L}\\p{N}])(?:' + alt + ')(?![\\p{L}\\p{N}])', 'giu'), () => true);
    }
    if (opts.minDigits > 0) hide('number', /\d[\d,.]*\d|\d/g, m => digitsOf(m).length >= opts.minDigits);
    const out = s.replace(/\uE000([\uE100-\uE1FF])([\uE100-\uE1FF])\uE001/g, (m, a, b) => found[((a.charCodeAt(0) - 0xE100) << 8) + (b.charCodeAt(0) - 0xE100)].text);
    const left = (out.match(/\d{5,}/g) || []).length;
    return { text: out, found, left };
  }

  const spec = {
    inputs: [
      { id: 'text', label: 'Text to clean (never saved)', type: 'textarea', rows: 8, wide: true, noSave: true,
        value: 'Salam Bilal, please send Rs 25,000 to my account PK36SCBL0000001123456702 (Ali Raza).\nMy CNIC is 35202-1234567-1. Call me on 0300-1234567 or email ali.raza@example.com.\nCard for the booking: 4111 1111 1111 1111, ref 99887766.' },
      { id: 'words', label: 'Also hide these words or names (comma separated)', type: 'text', value: 'Ali Raza, Bilal', noSave: true },
      { id: 'style', label: 'Replace with', type: 'select', value: 'label', options: Object.keys(STYLES).map(k => ({ value: k, label: STYLES[k] })) },
      { id: 'keep4', label: 'Keep the last 4 digits of numbers (for reference)', type: 'checkbox', value: false },
      { id: 'minDigits', label: 'Also hide any other number with at least this many digits (0 = off)', type: 'number', value: '6' },
      { id: 'cnic', label: 'CNIC numbers', type: 'checkbox', value: true },
      { id: 'phone', label: 'Phone numbers', type: 'checkbox', value: true },
      { id: 'email', label: 'Email addresses', type: 'checkbox', value: true },
      { id: 'card', label: 'Bank card numbers', type: 'checkbox', value: true },
      { id: 'iban', label: 'IBANs', type: 'checkbox', value: true }
    ],
    compute(v) {
      const text = String(v.text === undefined || v.text === null ? '' : v.text);
      if (!text.trim()) L.fail('Paste the text you want to clean.');
      if (text.length > MAX_TEXT) L.fail(`The text is too long (${L.fmt(text.length, 0)} characters). Clean at most ${L.fmt(MAX_TEXT, 0)} at a time.`);
      if (/[\uE000-\uF8FF]/.test(text)) L.fail('The text contains private-use characters this tool uses internally; remove them first.');
      const style = L.choice(STYLES, v.style, 'replacement style') && v.style;
      const minDigits = L.num(v.minDigits === '' ? '0' : v.minDigits, 'minimum digits', { integer: true, min: 0, max: 30 });
      const words = String(v.words || '').split(/[,\n]/).map(w => w.trim()).filter(Boolean);
      if (words.length > 50) L.fail('List at most 50 words or names to hide.');
      for (const w of words) if (w.length > 100) L.fail('Each word or name to hide must be under 100 characters.');
      const types = {};
      for (const k of ['cnic', 'phone', 'email', 'card', 'iban']) types[k] = on(v[k]);
      const r = shred(text, { types, words, minDigits, style, keep4: on(v.keep4) });
      const counts = {};
      for (const f of r.found) counts[f.type] = (counts[f.type] || 0) + 1;
      const rows = Object.keys(NAMES).filter(k => counts[k]).map(k => [NAMES[k], counts[k]]);
      return {
        items: [
          { label: 'Hidden', value: r.found.length === 0 ? 'Nothing found to hide' : `${r.found.length} item${r.found.length === 1 ? '' : 's'}` },
          { label: 'By kind', value: rows.map(x => `${x[0]} ${x[1]}`).join(', ') || '—' },
          { label: 'Still visible', value: r.left ? `${r.left} number${r.left === 1 ? '' : 's'} of 5 or more digits — check them` : 'No long numbers left' }
        ],
        text: r.text,
        table: rows.length ? { caption: 'What was hidden', columns: ['Kind', 'Count'], rows } : undefined,
        note: 'The hidden parts are removed, not encrypted: nothing can bring them back. Always read the result before you share it; automatic finding can miss unusual formats (a name not in your list, a number written in words).'
      };
    }
  };
  return { meta, spec, shred, luhn, ibanValid };
});
