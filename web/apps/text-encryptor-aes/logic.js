(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'text-encryptor-aes', name: 'Text Encryptor (AES)', tagline: 'Encrypt text with a password in the browser',
    features: ['AES-256-GCM with a key made from your password (PBKDF2-SHA-256, 600,000 rounds)', 'A fresh random salt and nonce every time, so the same text never encrypts the same way',
      'Detects a wrong password or changed text instead of showing garbage', 'Output is plain text you can paste into a chat, email or note', 'Uses the browser\u2019s own Web Crypto; nothing is uploaded'] };

  const PREFIX = 'SA-AES1:';
  const ITER = 600000, SALT = 16, IV = 12, TAG = 16;
  const MAX_TEXT = 1000000;
  const STORED = 'Like every smallApps tool, this page keeps what you typed (text and password) in this browser for next time: press Reset when you are done, especially on a shared computer.';

  function subtle() {
    const c = typeof globalThis !== 'undefined' ? globalThis.crypto : null;
    if (!c || !c.subtle || !c.getRandomValues) L.fail('This browser cannot encrypt on this page. Open it over https in an up-to-date browser.');
    return c;
  }
  function toB64(bytes) { let s = ''; for (let i = 0; i < bytes.length; i += 0x8000) s += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000)); return btoa(s); }
  function fromB64(text) {
    const t = text.replace(/\s+/g, '');
    if (!/^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$/.test(t)) L.fail('The encrypted text is damaged: it has characters that cannot be in it, or part of it is missing. Copy all of it again.');
    const s = atob(t);
    const out = new Uint8Array(s.length);
    for (let i = 0; i < s.length; i++) out[i] = s.charCodeAt(i);
    return out;
  }

  async function keyFrom(password, salt, usage) {
    const c = subtle();
    const base = await c.subtle.importKey('raw', new TextEncoder().encode(password), 'PBKDF2', false, ['deriveKey']);
    return c.subtle.deriveKey({ name: 'PBKDF2', salt, iterations: ITER, hash: 'SHA-256' }, base, { name: 'AES-GCM', length: 256 }, false, [usage]);
  }

  /** Encrypt with a given salt and nonce (tests); encrypt() picks random ones. */
  async function encryptWith(text, password, salt, iv) {
    const key = await keyFrom(password, salt, 'encrypt');
    const ct = new Uint8Array(await subtle().subtle.encrypt({ name: 'AES-GCM', iv }, key, new TextEncoder().encode(text)));
    const all = new Uint8Array(SALT + IV + ct.length);
    all.set(salt, 0); all.set(iv, SALT); all.set(ct, SALT + IV);
    return PREFIX + toB64(all);
  }
  function encrypt(text, password) {
    const c = subtle();
    return encryptWith(text, password, c.getRandomValues(new Uint8Array(SALT)), c.getRandomValues(new Uint8Array(IV)));
  }

  async function decrypt(box, password) {
    const t = String(box).trim();
    if (!t.startsWith(PREFIX)) L.fail(`This is not text made by this tool: it should start with ${PREFIX}`);
    const all = fromB64(t.slice(PREFIX.length));
    if (all.length < SALT + IV + TAG) L.fail('The encrypted text is too short: part of it is missing. Copy all of it again.');
    const key = await keyFrom(password, all.subarray(0, SALT), 'decrypt');
    let plain;
    try {
      plain = await subtle().subtle.decrypt({ name: 'AES-GCM', iv: all.subarray(SALT, SALT + IV) }, key, all.subarray(SALT + IV));
    } catch (e) {
      L.fail('Wrong password, or the encrypted text was changed. Check the password (capitals count) and copy the whole text again.');
    }
    return new TextDecoder().decode(plain);
  }

  const spec = {
    button: 'Encrypt / decrypt',
    inputs: [
      { id: 'mode', label: 'What to do', type: 'select', value: 'encrypt', options: [{ value: 'encrypt', label: 'Encrypt my text' }, { value: 'decrypt', label: 'Decrypt text made here' }] },
      { id: 'text', label: 'Text', type: 'textarea', rows: 6, wide: true, value: 'The locker code is 4471. Meet at Gate 2 at 5 pm.' },
      { id: 'password', label: 'Password', type: 'text', value: 'mango-river-lamp-47', help: 'Share the password another way (in person or a call), never in the same message.' }
    ],
    async compute(v) {
      const mode = v.mode;
      if (mode !== 'encrypt' && mode !== 'decrypt') L.fail('Choose encrypt or decrypt.');
      const text = String(v.text === undefined || v.text === null ? '' : v.text);
      const password = String(v.password === undefined || v.password === null ? '' : v.password);
      if (!password) L.fail('Enter a password.');
      if (password.length > 1000) L.fail('Use a password of at most 1,000 characters.');
      if (!text.trim()) L.fail(mode === 'encrypt' ? 'Type or paste the text to encrypt.' : 'Paste the encrypted text (it starts with ' + PREFIX + ').');
      if (text.length > MAX_TEXT) L.fail('Use at most 1,000,000 characters at a time.');
      if (mode === 'encrypt') {
        if (text.trim().startsWith(PREFIX)) L.fail('This text is already encrypted. Choose "Decrypt text made here" to read it.');
        const out = await encrypt(text, password);
        const items = [
          { label: 'Encrypted', value: `${L.fmt(text.length, 0)} characters in, ${L.fmt(out.length, 0)} out` },
          { label: 'Method', value: 'AES-256-GCM, key from PBKDF2-SHA-256 (600,000 rounds), random salt and nonce' },
          { label: 'To read it', value: 'Open this tool, choose Decrypt, paste the whole text and the same password' }
        ];
        if ([...password].length < 10) items.push({ label: 'Password warning', value: `Only ${[...password].length} characters: someone with the text could guess it. Use 4 or more random words.` });
        return { items, text: out, filename: 'encrypted.txt', note: 'If you forget the password, the text cannot be recovered by anyone. ' + STORED };
      }
      const plain = await decrypt(text, password);
      return {
        items: [{ label: 'Decrypted', value: `${L.fmt(plain.length, 0)} characters` }, { label: 'Check', value: 'Password correct and text unchanged (GCM tag verified)' }, { label: 'Method', value: 'AES-256-GCM, PBKDF2-SHA-256 (600,000 rounds)' }],
        text: plain, filename: 'decrypted.txt',
        note: STORED
      };
    }
  };
  return { meta, spec, encrypt, encryptWith, decrypt, PREFIX };
});
