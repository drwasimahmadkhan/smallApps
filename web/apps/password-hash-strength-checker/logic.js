(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'password-hash-strength-checker', name: 'Password Hash Strength Checker', tagline: 'Estimate how long a password takes to crack',
    features: ['How long a stolen password hash would resist guessing: MD5, SHA-1, SHA-256, SHA-512, Windows NTLM, Wi-Fi WPA2, PBKDF2 and bcrypt side by side',
      'Shows why slow hashes (bcrypt, PBKDF2) protect even ordinary passwords far better than fast ones', 'Average and worst-case time for one GPU or a whole rig, or your own guesses per second',
      'Spots very common passwords and word + numbers patterns that crackers try first', 'The password is checked only in this browser and never saved']
  };

  // Guesses per second for one high-end gaming GPU (approximate public hashcat benchmark figures for an
  // RTX 4090). Example values only: real speeds depend on the hardware, software and settings.
  const HASHES = {
    ntlm: ['Windows NTLM', 288.5e9],
    md5: ['MD5', 164.1e9],
    sha1: ['SHA-1', 50.6e9],
    sha256: ['SHA-256 (single round)', 22.0e9],
    sha512: ['SHA-512 (single round)', 7.48e9],
    wpa2: ['Wi-Fi WPA/WPA2 password (PBKDF2, 4,096 rounds)', 2.53e6],
    pbkdf2: ['PBKDF2-SHA256, 600,000 rounds', 8.87e6 * 999 / 600000],
    bcrypt: ['bcrypt (cost below)', null],
    custom: ['My own guesses per second (below)', null]
  };
  const BCRYPT_COST5 = 184e3; // bcrypt speed at cost 5; each +1 cost halves it.

  // Very common passwords, most common first (from public leak studies, plus local favourites).
  const COMMON = ['123456', 'password', '123456789', '12345678', '12345', 'qwerty', '1234567', '111111', '123123', 'abc123', '1234567890', 'password1', '000000', 'iloveyou', '1234',
    'qwerty123', '1q2w3e4r', 'admin', '654321', '666666', '987654321', 'welcome', 'monkey', 'dragon', 'letmein', 'football', 'sunshine', 'princess', 'master', 'shadow',
    'superman', 'qwertyuiop', 'asdfghjkl', 'pakistan', 'pakistan123', 'bismillah', '786786', 'pakistan786', 'allah786', 'cricket', 'karachi', 'lahore', 'zxcvbnm',
    'passw0rd', 'p@ssw0rd', 'admin123', 'test123', 'login', 'hello123', 'computer', '112233', '121212', '7777777', '00000000', '11111111', '88888888', 'pakistan1'];
  // Words people build passwords from (lower case), roughly most common first.
  const WORDS = ['password', 'love', 'pakistan', 'allah', 'bismillah', 'muhammad', 'mohammad', 'ali', 'ahmed', 'ahmad', 'khan', 'hassan', 'hussain', 'fatima', 'ayesha', 'zainab',
    'usman', 'imran', 'babar', 'cricket', 'karachi', 'lahore', 'islamabad', 'peshawar', 'quetta', 'multan', 'faisalabad', 'jannat', 'jaan', 'pyar', 'admin', 'welcome', 'hello',
    'dragon', 'monkey', 'master', 'shadow', 'sunshine', 'princess', 'football', 'superman', 'batman', 'qwerty', 'secret', 'summer', 'winter', 'spring', 'google', 'facebook',
    'iloveyou', 'baby', 'angel', 'family', 'friend', 'freedom', 'star', 'king', 'queen', 'lucky', 'happy', 'money', 'pass', 'test', 'user', 'login', 'computer', 'internet',
    'sajid', 'bilal', 'hamza', 'umar', 'omar', 'abdullah', 'sana', 'maryam', 'hira', 'sara', 'noor', 'asad', 'faisal', 'kamran', 'adnan', 'zeeshan', 'waqas', 'rizwan',
    'pindi', 'rawalpindi', 'sialkot', 'gujranwala', 'hyderabad', 'sukkur', 'mardan', 'swat', 'abbottabad', 'mobile', 'phone', 'apple', 'samsung', 'nokia', 'flower', 'tiger', 'lion'];
  const LEET = { '@': 'a', 4: 'a', 3: 'e', 1: 'i', '!': 'i', 0: 'o', $: 's', 5: 's', 7: 't' };

  const LOG10 = Math.log10;

  /** Characters an attacker must try per position, by the kinds of character used. */
  function pool(pw) {
    let n = 0;
    if (/[a-z]/.test(pw)) n += 26;
    if (/[A-Z]/.test(pw)) n += 26;
    if (/[0-9]/.test(pw)) n += 10;
    if (/[ !-/:-@[-`{-~]/.test(pw)) n += 33;
    if (/[^\x20-\x7e]/u.test(pw)) n += 100; // letters of other scripts and emoji (rough)
    return n;
  }

  function choose(n, k) { let r = 1; for (let i = 1; i <= k; i++) r = r * (n - k + i) / i; return r; }

  /** log10 of the guesses a word-list attack needs, or null when the password is not built on a known word. */
  function dictionaryLog10(pw) {
    const lower = pw.toLowerCase();
    const c = COMMON.indexOf(lower);
    if (c >= 0) return { lg: LOG10(c + 1), how: `on the list of most common passwords (number ${c + 1})` };
    const m = /^(.*?)([0-9!-/:-@[-`{-~]*)$/.exec(pw);
    const base = m[1], tail = m[2];
    if (base.length < 3) return null;
    let leet = 0;
    const plain = [...base].map(ch => { if (LEET[ch] !== undefined && !/[a-z]/i.test(ch)) { leet++; return LEET[ch]; } return ch; }).join('');
    if (!/^[A-Za-z]+$/.test(plain)) return null;
    const caseFactor = plain === plain.toLowerCase() ? 1 : plain === plain[0].toUpperCase() + plain.slice(1).toLowerCase() || plain === plain.toUpperCase() ? 2 : null;
    if (caseFactor === null) return null;
    const w = WORDS.indexOf(plain.toLowerCase());
    if (w < 0) return null;
    const digits = (tail.match(/[0-9]/g) || []).length, symbols = tail.length - digits;
    const lg = LOG10(w + 1) + LOG10(caseFactor) + leet * LOG10(2) + digits + symbols * LOG10(33) + LOG10(choose(tail.length, symbols));
    return { lg, how: `the word "${plain.toLowerCase()}"${leet ? ' with look-alike swaps' : ''}${tail ? ` plus "${tail}"` : ''}` };
  }

  /** Estimated guesses (log10) and how an attacker would find it. */
  function estimate(pw) {
    const len = [...pw].length, p = pool(pw);
    const brute = len * LOG10(p);
    const dict = dictionaryLog10(pw);
    // A passphrase of separate words: each word could come from a 7,776-word list (Diceware),
    // so a word-list attack does not need to guess letter by letter.
    const words = /^[a-z]{2,12}(?:[ \-_.][a-z]{2,12}){2,}$/i.test(pw) ? pw.split(/[ \-_.]/).length : 0;
    if (words && words * LOG10(7776) < brute && (!dict || words * LOG10(7776) < dict.lg)) return { lg: words * LOG10(7776), how: `a passphrase attack: ${words} words, each assumed to come from a 7,776-word list`, len, pool: p, brute };
    if (dict && dict.lg < brute) return { lg: dict.lg, how: 'word-list attack: ' + dict.how, len, pool: p, brute };
    return { lg: brute, how: `trying every combination of ${len} characters from a set of ${p}`, len, pool: p, brute };
  }

  /** A length of time given as log10 of seconds, in words. */
  function duration(lg) {
    if (!Number.isFinite(lg) || lg < 0) return 'less than a second';
    const sec = Math.pow(10, Math.min(lg, 300));
    const show = (x, unit) => { const r = x < 10 ? L.round(x, 1) : Math.round(x); return `${L.fmt(r, x < 10 && r % 1 ? 1 : 0)} ${unit}${r === 1 ? '' : 's'}`; };
    const YEAR = 31557600;
    // Each unit is used until its value would round up to the next unit (59.96 seconds is 1 minute).
    if (sec < 59.5) return show(sec, 'second');
    if (sec < 59.5 * 60) return show(sec / 60, 'minute');
    if (sec < 23.5 * 3600) return show(sec / 3600, 'hour');
    if (sec < YEAR - 43200) return show(sec / 86400, 'day');
    const years = sec / YEAR, ly = lg - LOG10(YEAR);
    if (years < 999.5) return show(Math.max(1, years), 'year');
    if (ly >= 15) return `about 10^${Math.floor(ly)} years`;
    const big = [[1e12, 'trillion'], [1e9, 'billion'], [1e6, 'million']].find(([v]) => years >= v * 0.9995) || [1e3, 'thousand'];
    const x = years / big[0];
    return `${L.fmt(x < 10 ? L.round(x, 1) : Math.round(x), x < 10 && L.round(x, 1) % 1 ? 1 : 0)} ${big[1]} years`;
  }

  function speedText(s) {
    const units = [[1e12, 'trillion'], [1e9, 'billion'], [1e6, 'million'], [1e3, 'thousand']];
    const u = units.find(([v]) => s >= v);
    return u ? `${L.fmtSmart(L.round(s / u[0], s / u[0] < 10 ? 2 : 1), 2)} ${u[1]}/s` : `${L.fmtSmart(L.round(s, 1), 1)}/s`;
  }

  function verdict(lgSec) {
    return lgSec < LOG10(3600) ? 'Very weak: cracked in under an hour' : lgSec < LOG10(30 * 86400) ? 'Weak: cracked within a month'
      : lgSec < LOG10(100 * 31557600) ? 'Fair: a patient attacker could crack it' : lgSec < LOG10(1e6 * 31557600) ? 'Strong' : 'Very strong';
  }

  const spec = {
    inputs: [
      { id: 'pw', label: 'Password to test', type: 'text', value: 'Pakistan@123', noSave: true, help: 'Checked only in this browser and never saved.' },
      { id: 'hash', label: 'How the site stores it', type: 'select', value: 'bcrypt', options: Object.keys(HASHES).map(k => ({ value: k, label: HASHES[k][0] })) },
      { id: 'cost', label: 'bcrypt cost (work factor)', type: 'number', value: '10', help: 'Used for bcrypt only. 10 to 12 is common; each +1 doubles the work.' },
      { id: 'gpus', label: 'Attacker GPUs', type: 'number', value: '1', help: 'A serious attacker may rent dozens or hundreds.' },
      { id: 'speed', label: 'My own guesses per second', type: 'number', value: '1000000', help: 'Used only for "My own guesses per second".' }
    ],
    compute(v) {
      const pw = String(v.pw === undefined || v.pw === null ? '' : v.pw);
      if (!pw) L.fail('Type a password to test.');
      if ([...pw].length > 128) L.fail('Test passwords of at most 128 characters.');
      const hash = v.hash === undefined || v.hash === '' ? 'bcrypt' : v.hash;
      L.choice(HASHES, hash, 'hash type');
      const cost = L.num(v.cost, 'bcrypt cost', { integer: true, min: 4, max: 31 });
      const gpus = L.num(v.gpus, 'Attacker GPUs', { integer: true, min: 1, max: 1000000 });
      const custom = hash === 'custom' ? L.num(v.speed, 'Guesses per second', { positive: true, max: 1e18 }) : null;
      const perGpu = k => (k === 'bcrypt' ? BCRYPT_COST5 * Math.pow(2, 5 - cost) : HASHES[k][1]);
      const e = estimate(pw);
      const avgLg = s => e.lg - LOG10(2) - LOG10(s);
      const speed = custom !== null ? custom : perGpu(hash) * gpus;
      const chosen = custom !== null ? 'your speed' : `${HASHES[hash][0].replace(' (cost below)', ` cost ${cost}`)}${gpus > 1 ? `, ${L.fmt(gpus, 0)} GPUs` : ', 1 GPU'}`;
      const rows = Object.keys(HASHES).filter(k => k !== 'custom').map(k => {
        const s = perGpu(k) * gpus;
        return [k === 'bcrypt' ? `bcrypt cost ${cost}` : HASHES[k][0], speedText(s), duration(avgLg(s)), duration(e.lg - LOG10(s))];
      });
      const guessesText = e.lg < 15 ? L.fmt(Math.round(Math.pow(10, e.lg)), 0) : `about 10^${Math.floor(e.lg)}`;
      return {
        items: [
          { label: `Average time to crack (${chosen})`, value: duration(avgLg(speed)), highlight: true },
          { label: 'Rating against this hash', value: verdict(avgLg(speed)) },
          { label: 'Worst case (every guess tried)', value: duration(e.lg - LOG10(speed)) },
          { label: 'Guesses needed (estimate)', value: guessesText },
          { label: 'How it would be found', value: e.how },
          { label: 'Attacker speed', value: speedText(speed) }
        ],
        table: { caption: `The same password under each way of storing it (${gpus === 1 ? '1 GPU' : L.fmt(gpus, 0) + ' GPUs'}; average, then worst case)`, columns: ['Stored with', 'Guesses per second', 'Average', 'Worst case'], rows },
        note: 'Estimates only. Speeds are example figures for one high-end gaming GPU (approximate public hashcat benchmarks), not current measurements; real attackers may use many GPUs and lists of billions of leaked passwords, so any password built on a real word or name is weaker than shown. ' +
          'The time only matters after a site\'s password database is stolen; logging in online is usually rate-limited. A unique password per site and two-step login matter more. For a detailed pattern check, use the Password Strength Meter app.'
      };
    }
  };
  return { meta, spec, pool, estimate, dictionaryLog10, duration, speedText, HASHES };
});
