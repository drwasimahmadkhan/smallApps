(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'text-to-speech-reader', name: 'Text to Speech Reader', tagline: 'Read any text aloud with the browser voice',
    features: ['Reads pasted text aloud with the voices built into your browser and device', 'English (US, UK, India), Urdu, Hindi and Arabic, using a matching voice when your device has one',
      'Speed and pitch controls; start from any numbered sentence', 'Splits long text into sentences so browsers do not stop half-way, and shows which sentence is being read',
      'Word count and an estimate of the listening time', 'Prefers on-device voices, so private text is not sent to an online voice service']
  };

  const LANGS = { 'en-US': 'English (US)', 'en-GB': 'English (UK)', 'en-IN': 'English (India / Pakistan accent)', 'ur-PK': 'Urdu', 'hi-IN': 'Hindi', 'ar-SA': 'Arabic' };
  const MAX_CHUNK = 200;

  /** Splits text into sentence-sized pieces of at most MAX_CHUNK characters. */
  function chunks(text) {
    const out = [];
    const sentences = String(text).replace(/\s+/g, ' ').trim().split(/(?<=[.!?۔؟])\s+/);
    for (let s of sentences) {
      while ([...s].length > MAX_CHUNK) {
        const head = s.slice(0, MAX_CHUNK);
        let cut = Math.max(head.lastIndexOf(', '), head.lastIndexOf('، '), head.lastIndexOf('; '));
        cut = cut > 40 ? cut + 1 : head.lastIndexOf(' ');
        if (cut < 20) cut = MAX_CHUNK;
        out.push(s.slice(0, cut).trim()); s = s.slice(cut).trim();
      }
      if (s) out.push(s);
    }
    return out;
  }

  function words(text) { const m = String(text).trim().match(/\S+/g); return m ? m.length : 0; }

  // ---- Speech (browser only; tests can pass a stand-in) ----
  let env = typeof window !== 'undefined' ? window : null;
  function setSpeech(e) { env = e; spokenKey = null; state = { reading: false, at: -1, done: false }; }
  let spokenKey = null;
  let state = { reading: false, at: -1, done: false };
  function synth() { return env && env.speechSynthesis && typeof env.SpeechSynthesisUtterance === 'function' ? env.speechSynthesis : null; }
  function refresh() { if (env && env.SmallRuntime && typeof setTimeout === 'function') setTimeout(() => env.SmallRuntime.run(), 0); }
  if (env && env.speechSynthesis && env.speechSynthesis.addEventListener) {
    try { env.speechSynthesis.addEventListener('voiceschanged', refresh); } catch (e) { /* older browsers */ }
  }

  /** Best voice for a language: exact match first, then the same language; on-device voices first when asked. */
  function pickVoice(voices, lang, localFirst) {
    const base = lang.split('-')[0];
    const score = v => (v.lang === lang || String(v.lang).replace('_', '-') === lang ? 0 : String(v.lang).toLowerCase().startsWith(base) ? 2 : 9) + (localFirst && v.localService === false ? 1 : 0);
    const list = (voices || []).filter(v => score(v) < 9).sort((a, b) => score(a) - score(b));
    return { voice: list[0] || null, count: list.length };
  }

  function speak(parts, from, lang, voice, rate, pitch) {
    const s = synth();
    s.cancel();
    state = { reading: true, at: from, done: false };
    parts.slice(from).forEach((p, k) => {
      const u = new env.SpeechSynthesisUtterance(p);
      u.lang = lang; u.rate = rate; u.pitch = pitch;
      if (voice) u.voice = voice;
      const i = from + k;
      u.onstart = () => { state.at = i; refresh(); };
      if (i === parts.length - 1) u.onend = () => { state = { reading: false, at: -1, done: true }; refresh(); };
      s.speak(u);
    });
  }

  const spec = {
    inputs: [
      { id: 'text', label: 'Text to read', type: 'textarea', rows: 8, wide: true, value: 'Assalam o Alaikum! This page reads any text aloud using your browser\'s own voice. Paste an article, a letter or your notes, choose a speed, and tick "Read aloud".' },
      { id: 'lang', label: 'Language and accent', type: 'select', value: 'en-GB', options: Object.keys(LANGS).map(k => ({ value: k, label: LANGS[k] })) },
      { id: 'rate', label: 'Speed (0.5 to 2, 1 is normal)', type: 'number', value: '1' },
      { id: 'pitch', label: 'Pitch (0 to 2, 1 is normal)', type: 'number', value: '1' },
      { id: 'from', label: 'Start from sentence number', type: 'number', value: '1' },
      { id: 'local', label: 'Prefer on-device voices (private text stays on this device)', type: 'checkbox', value: true },
      { id: 'read', label: 'Read aloud (untick to stop)', type: 'checkbox', value: false, noSave: true }
    ],
    compute(v) {
      const text = String(v.text === undefined || v.text === null ? '' : v.text);
      if (!text.trim()) L.fail('Paste or type some text to read aloud.');
      if (text.length > 50000) L.fail('That is over 50,000 characters. Read it in parts of a few pages at a time.');
      const lang = v.lang === undefined || v.lang === '' ? 'en-GB' : v.lang;
      L.choice(LANGS, lang, 'language');
      const rate = L.num(v.rate, 'Speed', { min: 0.5, max: 2 });
      const pitch = L.num(v.pitch, 'Pitch', { min: 0, max: 2 });
      const parts = chunks(text);
      const from = L.num(v.from, 'Start from sentence number', { integer: true, min: 1, max: Math.max(1, parts.length) }) - 1;
      const n = words(text);
      const minutes = n / (150 * rate);
      const s = synth();
      const voices = s && typeof s.getVoices === 'function' ? s.getVoices() || [] : [];
      const pick = pickVoice(voices, lang, v.local !== false);
      const key = [text, lang, rate, pitch, from, v.local !== false].join('\u0000');
      let status;
      if (!s) status = 'This browser cannot read aloud. Try a recent Chrome, Edge, Safari or Firefox.';
      else if (v.read) {
        if (key !== spokenKey) { spokenKey = key; speak(parts, from, lang, pick.voice, rate, pitch); }
        status = state.done ? 'Finished. Untick and tick "Read aloud" to hear it again.' : `Reading sentence ${Math.max(state.at, from) + 1} of ${parts.length}`;
      } else {
        if (spokenKey !== null) { s.cancel(); spokenKey = null; state = { reading: false, at: -1, done: false }; }
        status = 'Ready: tick "Read aloud" to start';
      }
      const voiceText = !s ? 'none available' : pick.voice ? `${pick.voice.name}${pick.voice.localService === false ? ' (online voice: the text is sent to its provider)' : ' (on this device)'}`
        : voices.length ? `no ${LANGS[lang]} voice on this device: the browser's default voice will try, and may mispronounce it` : 'the browser\'s default (voice list not loaded yet)';
      const secs = Math.round(minutes * 60), mm = Math.floor(secs / 60), ss = secs % 60;
      return {
        items: [
          { label: 'Status', value: status, highlight: true },
          { label: 'Voice', value: voiceText },
          { label: 'Length', value: `${L.fmt(n, 0)} words in ${parts.length} ${parts.length === 1 ? 'sentence' : 'sentences'}` },
          { label: 'Listening time (estimate)', value: `${mm} min ${ss} s at ${L.fmtSmart(rate, 2)}× speed` }
        ],
        table: { caption: 'Sentences (use the number to start part-way)', columns: ['#', 'Sentence'], rows: parts.map((p, i) => [i + 1 === state.at + 1 && state.reading ? `▶ ${i + 1}` : i + 1, p]), limit: 500 },
        note: 'Voices come from your browser and device, so the sound and the languages on offer differ between phones and computers. Urdu voices are missing on many devices; Windows and Android can add one in their language settings. The time is a rough guide at about 150 words a minute.'
      };
    }
  };
  return { meta, spec, chunks, words, pickVoice, setSpeech };
});
