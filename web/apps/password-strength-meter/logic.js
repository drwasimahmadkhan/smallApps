(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'password-strength-meter', name: 'Password Strength Meter', tagline: 'Check strength and common mistakes',
    features: ['Estimates how many guesses an attacker needs, not just which characters you used', 'Spots common passwords, dictionary words and l33t swaps (p@ssw0rd)',
      'Finds keyboard runs (qwerty), sequences (1234, abcd), repeats and years', 'Flags your own name or details, and numbers shaped like a mobile number or CNIC',
      'Time to crack for an online attack and for a stolen password database'] };

  // Very common passwords, most common first (from public leak studies, plus local favourites).
  const COMMON = ['123456', 'password', '123456789', '12345678', '12345', 'qwerty', '1234567', '111111', '123123', 'abc123', '1234567890', 'password1', '000000', 'iloveyou', '1234',
    'qwerty123', '1q2w3e4r', 'admin', '654321', '666666', '987654321', 'welcome', 'monkey', 'dragon', 'letmein', 'football', 'sunshine', 'princess', 'baseball', 'master',
    'shadow', 'superman', 'michael', 'trustno1', 'qwertyuiop', 'asdfghjkl', 'pakistan', 'pakistan123', 'bismillah', '786786', '786', 'pakistan786', 'allah786', 'cricket',
    'karachi', 'lahore', 'islamabad', 'zxcvbnm', 'passw0rd', 'p@ssw0rd', 'admin123', 'test123', 'login', 'starwars', 'whatever', 'hello123', 'freedom', 'computer'];
  // Words people build passwords from (lower case), roughly most common first.
  const WORDS = ['password', 'love', 'pakistan', 'allah', 'bismillah', 'muhammad', 'mohammad', 'ali', 'ahmed', 'ahmad', 'khan', 'hassan', 'hussain', 'fatima', 'ayesha', 'zainab', 'usman',
    'imran', 'babar', 'shahid', 'afridi', 'cricket', 'karachi', 'lahore', 'islamabad', 'peshawar', 'quetta', 'multan', 'faisalabad', 'jannat', 'jaan', 'pyar', 'dil', 'admin', 'welcome',
    'hello', 'dragon', 'monkey', 'master', 'shadow', 'sunshine', 'princess', 'football', 'baseball', 'superman', 'batman', 'qwerty', 'secret', 'summer', 'winter', 'spring', 'autumn',
    'january', 'february', 'march', 'april', 'june', 'july', 'august', 'september', 'october', 'november', 'december', 'monday', 'friday', 'sunday', 'google', 'facebook', 'gmail',
    'apple', 'samsung', 'computer', 'internet', 'family', 'baby', 'angel', 'star', 'king', 'queen', 'lucky', 'happy', 'money', 'india', 'london', 'america', 'tiger', 'lion', 'eagle',
    'jesus', 'god', 'mother', 'father', 'sister', 'brother', 'friend', 'school', 'office', 'house', 'home', 'test', 'user', 'login', 'pass', 'word', 'free', 'magic', 'power', 'life'];
  const LEET = { '@': 'a', '4': 'a', '3': 'e', '1': 'i', '!': 'i', '0': 'o', '$': 's', '5': 's', '7': 't', '+': 't', '8': 'b', '9': 'g' };
  const KEYROWS = ['1234567890', 'qwertyuiop', 'asdfghjkl', 'zxcvbnm', '1qaz2wsx3edc4rfv5tgb6yhn7ujm8ik9ol0p'];
  const SPEEDS = { online: ['Online, rate-limited (100 guesses an hour)', 100 / 3600], fast: ['Online, no limit (10 guesses a second)', 10], slow: ['Stolen database, slow hash (10,000 a second)', 1e4], leak: ['Stolen database, fast hash (10 billion a second)', 1e10] };

  function charset(pw) {
    let n = 0;
    if (/[a-z]/.test(pw)) n += 26;
    if (/[A-Z]/.test(pw)) n += 26;
    if (/[0-9]/.test(pw)) n += 10;
    if (/[!-/:-@[-`{-~ ]/.test(pw)) n += 33;
    if (/[^\x20-\x7e]/.test(pw)) n += 100;
    return n || 1;
  }

  /** All pattern matches: { i, j (exclusive), kind, text, guesses }. */
  function findMatches(pw, personal) {
    const out = [];
    const low = pw.toLowerCase();
    const unleet = [...low].map(c => LEET[c] || c).join('');
    const n = pw.length;
    const push = (i, j, kind, guesses, extra) => out.push(Object.assign({ i, j, kind, text: pw.slice(i, j), guesses: Math.max(1, guesses) }, extra || {}));
    for (let i = 0; i < n; i++) {
      for (let j = i + 3; j <= n; j++) {
        const sub = low.slice(i, j), un = unleet.slice(i, j);
        const caps = /[A-Z]/.test(pw.slice(i, j)) ? (/^[A-Z][^A-Z]*$/.test(pw.slice(i, j)) ? 2 : 8) : 1;
        const leet = un !== sub;
        if (personal.includes(sub)) push(i, j, 'personal', 10 * caps);
        else if (personal.includes(un)) push(i, j, 'personal', 20 * caps, { leet: true });
        if (j - i >= 4 || COMMON.includes(sub)) {
          const w = WORDS.indexOf(un);
          if (w >= 0 && j - i >= 3) push(i, j, 'word', (w + 1) * caps * (leet ? 4 : 1), { leet });
          const c = COMMON.indexOf(sub), cu = COMMON.indexOf(un);
          if (c >= 0) push(i, j, 'common', (c + 1) * caps);
          else if (cu >= 0) push(i, j, 'common', (cu + 1) * caps * 4, { leet: true });
        }
      }
    }
    // keyboard runs and straight sequences (4+ keys, or 3+ for abc / 123)
    for (let i = 0; i < n; i++) {
      for (let j = i + 3; j <= n; j++) {
        const s = low.slice(i, j);
        if (j - i >= 4 && KEYROWS.some(r => r.includes(s) || [...r].reverse().join('').includes(s))) push(i, j, 'keyboard', 47 * (j - i) * 2);
        const d = s.charCodeAt(1) - s.charCodeAt(0);
        if ((d === 1 || d === -1) && [...s].every((ch, k) => k === 0 || s.charCodeAt(k) - s.charCodeAt(k - 1) === d) && /^([a-z]+|[0-9]+)$/.test(s)) push(i, j, 'sequence', (/[0-9]/.test(s) ? 10 : 26) * (j - i) * 2);
      }
    }
    // repeats: one character 3+ times, or a block repeated (abcabc)
    for (let i = 0; i < n; i++) {
      let j = i + 1; while (j < n && pw[j] === pw[i]) j++;
      if (j - i >= 3) push(i, j, 'repeat', charset(pw[i]) * (j - i));
      for (let len = 2; i + 2 * len <= n; len++) {
        const block = pw.slice(i, i + len);
        let k = i + len, times = 1;
        while (pw.slice(k, k + len) === block) { k += len; times++; }
        if (times >= 2) push(i, k, 'repeat', blockGuesses(block, personal) * times);
      }
    }
    // years 1950-2039 and date-like digit runs
    for (const m of pw.matchAll(/(?:19[5-9]\d|20[0-3]\d)/g)) push(m.index, m.index + 4, 'year', 90);
    for (const m of pw.matchAll(/\d{6,8}/g)) {
      const s = m[0];
      const dmy = /^(0[1-9]|[12]\d|3[01])(0[1-9]|1[0-2])(\d{2}|19\d{2}|20\d{2})$/.test(s), ymd = /^(19|20)\d{2}(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])$/.test(s);
      if (dmy || ymd) push(m.index, m.index + s.length, 'date', 365 * 100);
    }
    return out;
  }

  const blockMemo = new Map();
  /** Guesses for a block that is repeated: as hard as guessing the block once (so qwertyqwerty is weak). */
  function blockGuesses(block, personal) {
    const key = block + '\u0000' + personal.join('\u0000');
    if (!blockMemo.has(key)) { if (blockMemo.size > 2000) blockMemo.clear(); blockMemo.set(key, Math.pow(2, estimate(block, personal).bits)); }
    return blockMemo.get(key);
  }

  /** Fewest guesses (log2) over ways to split the password into matches and single unguessable characters. */
  function estimate(pw, personal) {
    const n = pw.length, card = charset(pw);
    const matches = findMatches(pw, personal || []);
    const bits = new Array(n + 1).fill(Infinity), back = new Array(n + 1).fill(null);
    bits[0] = 0;
    for (let j = 1; j <= n; j++) {
      if (bits[j - 1] + Math.log2(card) < bits[j]) { bits[j] = bits[j - 1] + Math.log2(card); back[j] = { i: j - 1, kind: 'brute' }; }
      for (const m of matches) if (m.j === j && bits[m.i] + Math.log2(m.guesses) < bits[j]) { bits[j] = bits[m.i] + Math.log2(m.guesses); back[j] = m; }
    }
    const used = [];
    for (let j = n; j > 0; j = back[j].i) if (back[j].kind !== 'brute') used.unshift(back[j]);
    let total = n ? bits[n] : 0;
    // A passphrase of separate words: assume each word could come from a 7,776-word list (Diceware),
    // since a word-list attack does not need to guess letter by letter.
    const words = /^[a-z]{2,12}(?:[ \-_.][a-z]{2,12}){2,}$/i.test(pw) ? pw.split(/[ \-_.]/).length : 0;
    if (words && words * Math.log2(7776) + Math.log2(4) < total) { total = words * Math.log2(7776) + Math.log2(4); used.length = 0; used.push({ kind: 'passphrase', text: pw, words }); }
    return { bits: total, card, used, matches };
  }

  function duration(sec) {
    if (sec < 1) return 'less than a second';
    const units = [['century', 'centuries', 3155760000], ['year', 'years', 31557600], ['month', 'months', 2629800], ['day', 'days', 86400], ['hour', 'hours', 3600], ['minute', 'minutes', 60], ['second', 'seconds', 1]];
    if (sec >= 3155760000 * 1000) return 'more than 1,000 centuries';
    for (const [one, many, s] of units) if (sec >= s) { const k = Math.floor(sec / s); return `${L.fmt(k, 0)} ${k === 1 ? one : many}`; }
    return 'less than a second';
  }

  function rating(bits) {
    const g = bits * Math.LOG10E * Math.LN2; // log10 of guesses
    return g < 3 ? 'Very weak' : g < 6 ? 'Weak' : g < 8 ? 'Fair' : g < 10 ? 'Strong' : 'Very strong';
  }

  const spec = {
    inputs: [
      { id: 'pw', label: 'Password to check', type: 'text', value: 'Pakistan@123' },
      { id: 'personal', label: 'Your name, family names, city, birth year (optional, comma separated)', type: 'text', value: 'Ayesha, Karachi, 1998', wide: true },
      { id: 'speed', label: 'Attack to compare against', type: 'select', value: 'slow', options: Object.keys(SPEEDS).map(k => ({ value: k, label: SPEEDS[k][0] })) }
    ],
    compute(v) {
      const pw = String(v.pw === undefined || v.pw === null ? '' : v.pw);
      if (!pw) L.fail('Type a password to check.');
      if (pw.length > 128) L.fail('Check passwords of at most 128 characters.');
      const speed = L.choice(SPEEDS, v.speed, 'attack type')[1];
      const personal = String(v.personal || '').split(/[,;\n]+/).map(s => s.trim().toLowerCase()).filter(s => s.length >= 3);
      if (personal.length > 20) L.fail('List at most 20 personal words.');
      const e = estimate(pw, personal);
      const kinds = new Set(e.used.map(m => m.kind));
      const mistakes = [];
      const len = [...pw].length;
      if (len < 8) mistakes.push(`Only ${len} characters: use at least 12, or 4 or more random words.`);
      else if (len < 12) mistakes.push(`${len} characters: 12 or more is much safer.`);
      if (e.matches.some(m => m.kind === 'common' && (m.j - m.i) * 10 >= pw.length * 6)) mistakes.push('It is on lists of the most common passwords, which attackers try first.');
      if (kinds.has('personal')) mistakes.push('It contains your own details (' + e.used.filter(m => m.kind === 'personal').map(m => `"${m.text}"`).join(', ') + '), which people who know you, or your social media, can guess.');
      if (kinds.has('passphrase') && e.used[0].words < 5) mistakes.push(`A passphrase of ${e.used[0].words} words: good, but 5 or more random words (not a phrase or song line) is safer.`);
      if (kinds.has('word')) mistakes.push('It is built on common words or names (' + e.used.filter(m => m.kind === 'word').map(m => `"${m.text}"`).join(', ') + ').');
      if (e.used.some(m => m.leet)) mistakes.push('Swapping letters for look-alikes (@ for a, 0 for o) does not fool cracking tools.');
      if (kinds.has('keyboard')) mistakes.push('It follows keys next to each other on the keyboard.');
      if (kinds.has('sequence')) mistakes.push('It has a straight sequence like 123 or abc.');
      if (kinds.has('repeat')) mistakes.push('It repeats characters or a chunk of text.');
      if (kinds.has('year') || kinds.has('date')) mistakes.push('It has a year or date, often a birthday or anniversary.');
      if (/^03\d{9}$/.test(pw) || /^\+?923\d{9}$/.test(pw)) mistakes.push('It looks like a Pakistani mobile number.');
      if (/^\d{13}$/.test(pw) || /^\d{5}-\d{7}-\d$/.test(pw)) mistakes.push('It looks like a CNIC number.');
      if (/^[A-Z][a-z]+[0-9!@#$%^&*.]+$/.test(pw)) mistakes.push('Capital first, then a word, then numbers or a symbol is the most predictable shape.');
      if (/^\d+$/.test(pw) && !mistakes.some(m => /mobile|CNIC/.test(m))) mistakes.push('Digits only: add letters and symbols, or use words.');
      const bits = e.bits;
      const guesses = Math.pow(2, bits);
      const crack = guesses / 2 / speed;
      return {
        items: [
          { label: 'Strength', value: rating(bits), highlight: true },
          { label: 'Estimated guesses', value: bits < 40 ? L.fmt(Math.round(guesses), 0) : `about 10^${Math.floor(bits * Math.LOG10E * Math.LN2)} (${L.fmt(bits, 1)} bits)` },
          { label: 'Time to crack, ' + SPEEDS[v.speed][0].replace(/ \(.*\)$/, '').toLowerCase(), value: duration(crack) },
          { label: 'Length and characters', value: `${len} characters from a set of ${e.card}` },
          { label: 'Mistakes found', value: mistakes.length ? String(mistakes.length) : 'none found' }
        ],
        table: { caption: 'What makes it guessable', columns: ['Problem'], rows: mistakes.length ? mistakes.map(m => [m]) : [['No common pattern found. Keep it unique to one site and use a password manager.']] },
        bars: Object.keys(SPEEDS).map(k => ({ label: SPEEDS[k][0], value: Math.min(100, Math.max(0, Math.log10(Math.max(1, guesses / 2 / SPEEDS[k][1])) / Math.log10(3155760000 * 100) * 100)), max: 100, display: duration(guesses / 2 / SPEEDS[k][1]) })),
        note: 'An estimate: attackers use far bigger word lists than this page knows, so a password built from any real word or name is weaker than shown. Checked only in this browser; nothing is sent anywhere. Like every smallApps tool, this page remembers what you typed in this browser: press Reset after checking a real password, or check one shaped like it instead.'
      };
    }
  };
  return { meta, spec, estimate, charset, duration, rating };
});
