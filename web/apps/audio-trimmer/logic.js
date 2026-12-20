(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'audio-trimmer', name: 'Audio Trimmer', tagline: 'Cut audio clips',
    features: ['Opens MP3, WAV, M4A (AAC), Ogg, WebM and other files your browser can play; nothing is uploaded',
      'Cut from a start to an end time, typed in seconds (75) or minutes:seconds (1:15.5)', 'Fade in and fade out (straight-line volume ramps)',
      'Normalise: raise or lower the volume so the loudest peak sits at −1, −3 or −6 dBFS', 'Keep stereo or mix down to mono',
      'Waveform of the whole file with the kept part marked, and a player for the clip', 'Saves the clip as a 16-bit WAV file (no MP3: browsers have no MP3 encoder built in)']
  };

  const NORMALISE = { off: null, '-1': -1, '-3': -3, '-6': -6 };
  const CHANNELS = { keep: 'keep', mono: 'mono' };
  const MAX_FADE = 600;

  /**
   * The clip from frame s0 (inclusive) to s1 (exclusive), with linear fades of nIn and nOut frames,
   * a gain, and optionally mixed to mono. Fade-in gain of frame i is i / nIn (0 at the first frame);
   * fade-out mirrors it (0 at the last frame). New arrays: the decoded file is never changed.
   */
  function cut(audio, s0, s1, nIn, nOut, gain, mono) {
    const n = s1 - s0;
    const src = audio.channels;
    const outCh = mono && src.length > 1 ? 1 : src.length;
    const out = [];
    for (let k = 0; k < outCh; k++) out.push(new Float32Array(n));
    for (let i = 0; i < n; i++) {
      let g = gain;
      if (i < nIn) g *= i / nIn;
      const fromEnd = n - 1 - i;
      if (fromEnd < nOut) g *= fromEnd / nOut;
      if (outCh === 1 && src.length > 1) {
        let s = 0;
        for (let k = 0; k < src.length; k++) s += src[k][s0 + i];
        out[0][i] = (s / src.length) * g;
      } else for (let k = 0; k < outCh; k++) out[k][i] = src[k][s0 + i] * g;
    }
    return { sampleRate: audio.sampleRate, channels: out };
  }

  /** Loudest sample of frames s0..s1 after fades (fades only lower the level), mixed to mono when asked. */
  function peakOf(audio, s0, s1, nIn, nOut, mono) {
    const probe = cut(audio, s0, s1, nIn, nOut, 1, mono);
    return L.audioPeak(probe);
  }

  const db = x => (x === -Infinity ? 'silent' : (x > 0 ? '+' : '') + L.fmt(x, 1) + ' dBFS');

  const spec = {
    inputs: [
      { id: 'file', label: 'Audio file', type: 'audio', wide: true, help: 'Decoded in your browser at 44.1 kHz. Up to about 12 minutes of stereo or 24 of mono.' },
      { id: 'start', label: 'Start (seconds or m:ss)', type: 'text', value: '0', placeholder: '0:12.5' },
      { id: 'end', label: 'End (blank = to the end)', type: 'text', value: '', placeholder: '1:30' },
      { id: 'fadeIn', label: 'Fade in (seconds)', type: 'number', value: '0' },
      { id: 'fadeOut', label: 'Fade out (seconds)', type: 'number', value: '0' },
      { id: 'normalise', label: 'Volume', type: 'select', value: 'off', options: [
        { value: 'off', label: 'Keep as it is' }, { value: '-1', label: 'Normalise peak to −1 dBFS (loud, safe)' },
        { value: '-3', label: 'Normalise peak to −3 dBFS' }, { value: '-6', label: 'Normalise peak to −6 dBFS (quieter)' }] },
      { id: 'channels', label: 'Channels', type: 'select', value: 'keep', options: [{ value: 'keep', label: 'Keep as in the file' }, { value: 'mono', label: 'Mix to mono (half the size of stereo)' }] },
      { id: 'name', label: 'File name', type: 'text', value: '', placeholder: 'clip' }
    ],
    compute(v) {
      const target = L.choice(NORMALISE, v.normalise, 'volume setting');
      const mono = L.choice(CHANNELS, v.channels, 'channel setting') === 'mono';
      const fadeIn = L.num(v.fadeIn === '' ? '0' : v.fadeIn, 'the fade-in', { min: 0, max: MAX_FADE });
      const fadeOut = L.num(v.fadeOut === '' ? '0' : v.fadeOut, 'the fade-out', { min: 0, max: MAX_FADE });
      const a = L.audioInput(v.file, 'this audio');
      if (!a) {
        return { items: [{ label: 'Audio', value: 'Choose an audio file above to trim it' }, { label: 'Times', value: 'Type 75 or 1:15 for 1 minute 15 seconds' }, { label: 'Saved as', value: '16-bit WAV' }],
          note: 'The file is opened and cut inside your browser; nothing is uploaded. Play the file under the chooser and pause to read the time you want.' };
      }
      const dur = a.duration, rate = a.sampleRate;
      const start = L.parseTime(v.start, 'the start', { blank: 0 });
      const end = L.parseTime(v.end, 'the end', { blank: dur });
      if (start >= dur) L.fail(`The start (${L.fmtTime(start)}) is at or past the end of the file, which is ${L.fmtTime(dur, 2)} long.`);
      if (end > dur + 0.006) L.fail(`The file is only ${L.fmtTime(dur, 2)} long, so the end can be at most that (leave End blank to keep to the end).`);
      if (end <= start) L.fail(`The end (${L.fmtTime(end)}) must be after the start (${L.fmtTime(start)}).`);
      // The length is shown to hundredths, so an end typed as shown (up to 0.005 s past the real end) is the end.
      const s0 = Math.round(start * rate), s1 = Math.min(a.frames, Math.round(end * rate));
      if (s1 - s0 < 1) L.fail('The clip is shorter than one sample. Move the end later.');
      const n = s1 - s0, len = n / rate;
      const nIn = Math.round(fadeIn * rate), nOut = Math.round(fadeOut * rate);
      if (nIn + nOut > n) L.fail(`The fades (${L.fmt(fadeIn, 2)} s in + ${L.fmt(fadeOut, 2)} s out) are longer than the clip (${L.fmt(len, 2)} s).`);

      const before = L.audioPeak({ channels: a.channels.map(c => c.subarray(s0, s1)) });
      let gain = 1, gainNote = '';
      if (target !== null) {
        const p = peakOf(a, s0, s1, nIn, nOut, mono);
        if (p === 0) gainNote = 'The clip is silent, so it was not normalised.';
        else {
          gain = Math.pow(10, target / 20) / p;
          if (20 * Math.log10(gain) > 20) gainNote = `Raised by ${L.fmt(20 * Math.log10(gain), 1)} dB: background noise is raised as much as the voice or music.`;
        }
      }
      const clip = cut(a, s0, s1, nIn, nOut, gain, mono);
      const after = L.audioPeak(clip);
      const chText = clip.channels.length === 1 ? 'mono' : clip.channels.length === 2 ? 'stereo' : clip.channels.length + ' channels';
      const base = String(v.name || '').trim() || String(a.name || 'audio').replace(/\.[A-Za-z0-9]{1,5}$/, '') + '-clip';
      const filename = L.mediaFilename(base, 'wav');
      const size = L.wavSize(n, clip.channels.length);
      const notes = [];
      if (gainNote) notes.push(gainNote);
      if (target === null && before >= 0.999) notes.push('The original already touches full scale here (it may have been clipped when it was made).');
      notes.push('Cut to the nearest sample (1/' + L.fmt(rate, 0) + ' of a second). Saved as uncompressed WAV, about ' + L.fileSize(rate * clip.channels.length * 2 * 60) + ' a minute.');
      return {
        items: [
          { label: 'Clip length', value: L.fmtTime(len, 2) + ' (' + L.fmt(len, 3) + ' s)' },
          { label: 'Kept', value: L.fmtTime(s0 / rate, 2) + ' to ' + L.fmtTime(s1 / rate, 2) + ' of ' + L.fmtTime(dur, 2) },
          { label: 'Peak level', value: db(L.dbfs(before)) + ' → ' + db(L.dbfs(after)) },
          { label: 'Volume change', value: gain === 1 ? 'none' : (gain > 1 ? '+' : '') + L.fmt(20 * Math.log10(gain), 2) + ' dB' },
          { label: 'Fades', value: fadeIn || fadeOut ? L.fmt(fadeIn, 2) + ' s in, ' + L.fmt(fadeOut, 2) + ' s out' : 'none' },
          { label: 'WAV file', value: L.fmt(rate, 0) + ' Hz, ' + chText + ', 16-bit, ' + L.fileSize(size) }
        ],
        svg: L.waveformSvg(a, { width: 800, height: 140, keepFrom: s0 / rate, keepTo: s1 / rate }), svgDownload: false,
        svgAlt: 'Waveform of the whole file; the greyed parts are cut off',
        files: [{ label: 'WAV', filename, wav: clip, preview: 'audio', caption: 'The clip: ' + L.fmtTime(len, 2) }],
        note: notes.join(' ')
      };
    }
  };

  return { meta, spec, cut };
});
