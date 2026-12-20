(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'audio-recorder', name: 'Audio Recorder', tagline: 'Record voice notes in the browser',
    features: ['Records from your microphone with Start and Stop, with a red notice and the time while it records',
      'Play the note back straight away; nothing is uploaded', 'Download it as WAV (works everywhere) or as the original small WebM, MP4 or Ogg file the browser made',
      'Smaller WAV for speech: 16 kHz or 22 kHz with a proper low-pass filter, mono or as recorded', 'Peak and average level, with a warning when the voice clipped or is very quiet',
      'Optional echo and noise reduction (the browser\'s own)', 'Up to 1 hour a recording; WAV for up to about 22 minutes (longer notes download as the original file)']
  };

  const RATES = { same: 0, 44100: 44100, 22050: 22050, 16000: 16000 };
  const CHANNELS = { mono: 'mono', keep: 'keep' };

  /**
   * Resamples one channel from `from` to `to` samples a second with a windowed-sinc (Blackman) filter.
   * Going down, the filter cuts just under the new Nyquist frequency (half the new rate), so high sounds
   * cannot fold back as false tones. Rates are whole numbers, so the filter repeats in to / gcd phases,
   * worked out once. Weights are scaled to sum to 1 (also at the edges), so steady levels stay exact.
   */
  function resample(x, from, to) {
    if (from === to) return x;
    const gcd = (a, b) => (b ? gcd(b, a % b) : a), g = gcd(from, to), phases = to / g;
    const n = Math.max(1, Math.round(x.length * to / from));
    const scale = Math.min(1, to / from), fc = 0.5 * scale * 0.9, half = Math.ceil(12 / scale);
    const taps = 2 * half + 1, W = new Float64Array(phases * taps);
    for (let p = 0; p < phases; p++) {
      const frac = p * g / to;
      let sum = 0;
      for (let j = -half; j <= half; j++) {
        const d = j - frac;
        let w = 0;
        if (Math.abs(d) < half) w = (d === 0 ? 2 * fc : Math.sin(2 * Math.PI * fc * d) / (Math.PI * d)) * (0.42 + 0.5 * Math.cos(Math.PI * d / half) + 0.08 * Math.cos(2 * Math.PI * d / half));
        W[p * taps + j + half] = w; sum += w;
      }
      for (let j = 0; j < taps; j++) W[p * taps + j] /= sum;
    }
    const out = new Float32Array(n), last = x.length - 1;
    for (let i = 0; i < n; i++) {
      const num = i * from, base = Math.floor(num / to), at = ((num - base * to) / g) * taps, k0 = base - half;
      let s = 0;
      if (k0 >= 0 && k0 + taps - 1 <= last) for (let j = 0; j < taps; j++) s += x[k0 + j] * W[at + j];
      else {
        let ws = 0;
        for (let j = 0; j < taps; j++) { const k = k0 + j; if (k >= 0 && k <= last) { s += x[k] * W[at + j]; ws += W[at + j]; } }
        s = ws ? s / ws : 0;
      }
      out[i] = s;
    }
    return out;
  }

  /** Average of the channels (one channel is returned as it is). */
  function mixMono(channels) {
    if (channels.length === 1) return channels[0];
    const n = channels[0].length, out = new Float32Array(n);
    for (const c of channels) for (let i = 0; i < n; i++) out[i] += c[i] / channels.length;
    return out;
  }

  // The recording's samples stay the same between runs, so converted copies are kept for them.
  const cache = new WeakMap();
  function cached(key, name, make) {
    let m = cache.get(key);
    if (!m) { m = new Map(); cache.set(key, m); }
    if (!m.has(name)) m.set(name, make());
    return m.get(name);
  }

  /** The WAV to save: the decoded recording at `rate` (0 = as decoded), mono or as recorded. */
  function wavAudio(audio, rate, mono) {
    const to = rate || audio.sampleRate;
    const src = mono ? [cached(audio.channels[0], 'mono', () => mixMono(audio.channels))] : audio.channels;
    return { sampleRate: to, channels: src.map(c => cached(c, 'r' + to, () => resample(c, audio.sampleRate, to))) };
  }

  /** Root-mean-square level of all channels, 0 to 1. */
  function rms(audio) {
    let s = 0, n = 0;
    for (const c of audio.channels) { for (let i = 0; i < c.length; i++) s += c[i] * c[i]; n += c.length; }
    return n ? Math.sqrt(s / n) : 0;
  }

  function levelAdvice(peakDb) {
    if (peakDb === -Infinity) return 'silent: check that the right microphone is chosen and not muted';
    if (peakDb >= -0.1) return 'clipped: the loudest parts hit the maximum and may sound harsh; speak a little further from the microphone';
    if (peakDb < -30) return 'very quiet: move closer to the microphone or raise its level in your sound settings';
    return 'good';
  }

  const spec = {
    inputs: [
      { id: 'rec', label: 'Voice note', type: 'record', source: 'microphone', wide: true, maxSeconds: 3600, sampleRate: 48000,
        options: v => ({ clean: v.clean !== false }), help: 'Your browser asks for the microphone the first time. Recording stops by itself after 1 hour.' },
      { id: 'clean', label: 'Reduce background noise and echo (the browser\'s own filters, used while recording)', type: 'checkbox', value: true },
      { id: 'rate', label: 'WAV quality', type: 'select', value: 'same', options: [
        { value: 'same', label: '48 kHz, as recorded (best)' }, { value: '44100', label: '44.1 kHz (CD rate)' },
        { value: '22050', label: '22 kHz (good for speech, half the size)' }, { value: '16000', label: '16 kHz (speech, a third of the size)' }] },
      { id: 'channels', label: 'WAV channels', type: 'select', value: 'mono', options: [{ value: 'mono', label: 'Mono (voice notes)' }, { value: 'keep', label: 'As recorded' }] },
      { id: 'name', label: 'File name', type: 'text', value: 'voice-note' }
    ],
    compute(v) {
      const rate = L.choice(RATES, v.rate, 'WAV quality');
      const mono = L.choice(CHANNELS, v.channels, 'channel setting') === 'mono';
      const name = String(v.name || '').trim();
      if (name.length > 80) L.fail('Keep the file name to 80 characters or fewer.');
      const rec = L.recordingInput(v.rec, 'the recording');
      if (!rec) {
        return { items: [{ label: 'Ready', value: 'Press Start recording, speak, then press Stop' }, { label: 'Saved as', value: 'WAV, or the original WebM / MP4 file' }, { label: 'Privacy', value: 'Recorded and kept in this page only' }],
          note: 'Works in current Chrome, Edge, Firefox and Safari (14.1 or later), on computers and phones. Keep this tab open while recording; the note is lost if you close or reload the page before downloading it.' };
      }
      const ext = L.mediaExtension(rec.type);
      const stem = name || 'voice-note';
      const original = { label: 'original ' + L.mediaFormatName(rec.type).split(' (')[0] + ' file', filename: L.mediaFilename(stem, ext), blob: rec.blob, preview: rec.audio ? undefined : 'audio' };
      const items = [], notes = [];
      if (rec.note) notes.push(rec.note);
      const a = rec.audio ? L.audioInput(rec.audio, 'the recording') : null;
      items.push({ label: 'Length', value: L.fmtTime(a ? a.duration : rec.duration, 1) + (a ? '' : ' (timed while recording)') });
      items.push({ label: 'Recorded file', value: L.mediaFormatName(rec.type) + ', ' + L.fileSize(rec.size) });
      if (!a) {
        items.push({ label: 'WAV', value: 'not available: ' + (rec.audioError || 'the browser could not decode its own recording') });
        notes.push('You can still download and play the original file.');
        return { items, files: [original], note: notes.join(' ') };
      }
      const wav = wavAudio(a, rate, mono);
      const frames = wav.channels[0].length, size = L.wavSize(frames, wav.channels.length);
      const peakDb = L.dbfs(L.audioPeak(a)), rmsDb = L.dbfs(rms(a));
      items.push({ label: 'WAV file', value: L.fmt(wav.sampleRate, 0) + ' Hz, ' + (wav.channels.length === 1 ? 'mono' : wav.channels.length === 2 ? 'stereo' : wav.channels.length + ' channels') + ', 16-bit, ' + L.fileSize(size) });
      items.push({ label: 'Peak level', value: (peakDb === -Infinity ? '' : L.fmt(peakDb, 1) + ' dBFS: ') + levelAdvice(peakDb) });
      items.push({ label: 'Average level (RMS)', value: rmsDb === -Infinity ? 'silent' : L.fmt(rmsDb, 1) + ' dBFS' });
      notes.push('WAV plays everywhere but is large (' + L.fileSize(wav.sampleRate * wav.channels.length * 2 * 60) + ' a minute here); the original ' + L.mediaFormatName(rec.type).split(' (')[0] + ' file is much smaller but some older players cannot open it.');
      return {
        items,
        svg: L.waveformSvg(a, { width: 800, height: 120 }), svgDownload: false, svgAlt: 'Waveform of the recording',
        files: [{ label: 'WAV', filename: L.mediaFilename(stem, 'wav'), wav, preview: 'audio', caption: 'Your recording: ' + L.fmtTime(a.duration, 1) }, original],
        note: notes.join(' ')
      };
    }
  };

  return { meta, spec, resample, mixMono, rms };
});
