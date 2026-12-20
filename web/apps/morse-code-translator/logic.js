(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'morse-code-translator',
    name: 'Morse Code Translator',
    tagline: 'Text to Morse and back with audio',
    features: ['Letters, digits, É and punctuation in international (ITU) Morse, plus the common extras ! & ; _ $', 'Reads Morse written with dots and dashes, • and –, / or | between words',
      'Plays the code as sound at your chosen speed and pitch', 'Transmission time by the standard PARIS timing']
  };

  const CODE = {
    A: '.-', B: '-...', C: '-.-.', D: '-..', E: '.', F: '..-.', G: '--.', H: '....', I: '..', J: '.---', K: '-.-', L: '.-..', M: '--',
    N: '-.', O: '---', P: '.--.', Q: '--.-', R: '.-.', S: '...', T: '-', U: '..-', V: '...-', W: '.--', X: '-..-', Y: '-.--', Z: '--..',
    0: '-----', 1: '.----', 2: '..---', 3: '...--', 4: '....-', 5: '.....', 6: '-....', 7: '--...', 8: '---..', 9: '----.',
    '.': '.-.-.-', ',': '--..--', '?': '..--..', "'": '.----.', '!': '-.-.--', '/': '-..-.', '(': '-.--.', ')': '-.--.-', '&': '.-...',
    ':': '---...', ';': '-.-.-.', '=': '-...-', '+': '.-.-.', '-': '-....-', '_': '..--.-', '"': '.-..-.', '$': '...-..-', '@': '.--.-.', 'É': '..-..'
  };
  const BACK = Object.fromEntries(Object.entries(CODE).map(([k, c]) => [c, k]));
  const MAX_CHARS = 10000;

  function encode(text) {
    const skipped = new Set();
    const lines = String(text).split(/\r?\n/).map(line => line.trim().split(/\s+/).filter(Boolean).map(word => {
      const codes = [];
      for (const ch of word.toUpperCase()) { if (CODE[ch]) codes.push(CODE[ch]); else skipped.add(ch); }
      return codes.join(' ');
    }).filter(Boolean).join(' / '));
    return { out: lines.join('\n'), skipped: [...skipped] };
  }

  function normalise(morse) {
    return String(morse).replace(/[•·∙]/g, '.').replace(/[–—−_]/g, '-');
  }

  /** Word breaks: / or | if the code uses them, otherwise two or more spaces. Returns lines of words of letters. */
  function split(morse) {
    const s = normalise(morse);
    const sep = /[/|]/.test(s) ? /\s*[/|]\s*/ : /\s{2,}/;
    return s.split(/\r?\n/).map(line => line.trim().split(sep).filter(w => w.trim()).map(w => w.trim().split(/\s+/)));
  }

  function decode(morse) {
    const unknown = new Set();
    const lines = split(morse).map(words => words.map(letters =>
      letters.map(c => { if (BACK[c]) return BACK[c]; unknown.add(c); return '*'; }).join('')).join(' '));
    return { out: lines.join('\n'), unknown: [...unknown], morse: split(morse).map(ws => ws.map(l => l.join(' ')).join(' / ')).join('\n') };
  }

  function looksLikeMorse(s) { return /[.\-•·–—]/.test(s) && /^[\s.\-•·∙–—−_/|]+$/.test(s); }

  /** Standard timing: dot 1 unit, dash 3, gap inside a letter 1, between letters 3, between words 7. */
  function timeline(morse) {
    const t = [];
    const words = String(morse).split(/\s*\/\s*|\n/).filter(w => w.trim());
    words.forEach((word, wi) => {
      if (wi) t.push([false, 7]);
      word.trim().split(/\s+/).forEach((letter, li) => {
        if (li) t.push([false, 3]);
        letter.split('').forEach((s, si) => { if (si) t.push([false, 1]); t.push([true, s === '-' ? 3 : 1]); });
      });
    });
    return t;
  }
  const units = morse => timeline(morse).reduce((a, x) => a + x[1], 0);

  // ---- Sound (browser only; no effect in Node tests) ----
  let ctx = null, prevPlay;
  function stop() { if (ctx) { try { ctx.close(); } catch (e) { /* already closed */ } ctx = null; } }
  function play(morse, wpm, freq) {
    const AC = typeof window !== 'undefined' && (window.AudioContext || window.webkitAudioContext);
    if (!AC) return false;
    stop();
    ctx = new AC();
    const osc = ctx.createOscillator(), gain = ctx.createGain();
    osc.type = 'sine'; osc.frequency.value = freq; gain.gain.value = 0;
    osc.connect(gain); gain.connect(ctx.destination);
    const unit = 1.2 / wpm, ramp = Math.min(0.005, unit / 4);
    let t = ctx.currentTime + 0.05;
    for (const [on, u] of timeline(morse)) {
      const d = u * unit;
      if (on) {
        gain.gain.setValueAtTime(0, t); gain.gain.linearRampToValueAtTime(0.4, t + ramp);
        gain.gain.setValueAtTime(0.4, t + d - ramp); gain.gain.linearRampToValueAtTime(0, t + d);
      }
      t += d;
    }
    osc.start(); osc.stop(t + 0.05);
    return true;
  }

  /** Under a minute to 0.1 s; otherwise whole seconds, rounded before splitting so 119.8 s is "2 min 0 s", never "1 min 60 s". */
  function seconds(s) {
    if (s < 59.95) return L.fmt(s, 1) + ' s';
    const r = Math.round(s);
    return Math.floor(r / 60) + ' min ' + (r % 60) + ' s';
  }

  const spec = {
    inputs: [
      { id: 'text', label: 'Text or Morse code', type: 'textarea', value: 'SOS Help needed', wide: true },
      { id: 'direction', label: 'Direction', type: 'select', value: 'auto', options: [{ value: 'auto', label: 'Detect automatically' }, { value: 'encode', label: 'Text → Morse' }, { value: 'decode', label: 'Morse → Text' }] },
      { id: 'wpm', label: 'Speed (words per minute)', type: 'number', value: '20' },
      { id: 'freq', label: 'Tone pitch (Hz)', type: 'number', value: '600' },
      { id: 'play', label: 'Play sound (untick and tick again to replay)', type: 'checkbox', value: false }
    ],
    compute(v) {
      const text = String(v.text === undefined ? '' : v.text);
      if (!text.trim()) L.fail('Type some text or Morse code.');
      if (text.length > MAX_CHARS) L.fail('Keep it under 10,000 characters.');
      const wpm = L.num(v.wpm, 'Speed', { min: 5, max: 60 });
      const freq = L.num(v.freq, 'Tone pitch', { min: 200, max: 2000 });
      if (!['auto', 'encode', 'decode'].includes(v.direction)) L.fail('Choose a direction.');
      const dir = v.direction === 'auto' ? (looksLikeMorse(text) ? 'decode' : 'encode') : v.direction;
      let morse, out, note = '';
      if (dir === 'encode') {
        const e = encode(text);
        if (!e.out) L.fail('None of these characters have a Morse code. Use letters A–Z, digits and common punctuation.');
        morse = out = e.out;
        if (e.skipped.length) note = `Skipped characters that have no Morse code: ${e.skipped.slice(0, 20).join(' ')}`;
      } else {
        if (/[^\s.\-•·∙–—−_/|]/.test(text)) L.fail('Morse code may only contain dots, dashes, spaces and / or | between words.');
        const d = decode(text);
        out = d.out;
        morse = d.morse;
        if (d.unknown.length) note = `Not valid Morse, shown as *: ${d.unknown.slice(0, 10).join('  ')}`;
      }
      const u = units(morse), dotMs = 1200 / wpm;
      const items = [
        { label: dir === 'encode' ? 'Morse code' : 'Text', value: out.length > 300 ? out.slice(0, 300) + '…' : out },
        { label: 'Direction', value: dir === 'encode' ? 'Text → Morse' : 'Morse → Text' },
        { label: `Time to send at ${L.fmtSmart(wpm, 1)} WPM`, value: seconds(u * dotMs / 1000) },
        { label: 'Dot length', value: L.fmt(dotMs, 0) + ' ms (dash ' + L.fmt(dotMs * 3, 0) + ' ms)' },
        { label: 'Timing units', value: String(u) }
      ];
      const want = !!v.play;
      if (want && prevPlay === false) {
        if (u * dotMs > 600000) note = (note ? note + ' ' : '') + 'Too long to play (over 10 minutes).';
        else if (!play(morse, wpm, freq)) note = (note ? note + ' ' : '') + 'This browser cannot play sound.';
      } else if (!want && prevPlay) stop();
      prevPlay = want;
      return { items, text: out, filename: dir === 'encode' ? 'morse.txt' : 'decoded.txt', note };
    }
  };
  return { meta, spec, encode, decode, timeline, units, seconds };
});
