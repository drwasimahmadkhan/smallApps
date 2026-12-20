(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'focus-sound-generator', name: 'Focus Sound Generator', tagline: 'White, pink and brown noise in the browser',
    features: ['White, pink and brown noise made on your device: nothing to download or stream', 'Volume, a gentle fade-in, and a timer that fades out and stops (or play until you stop it)',
      'Seamless loop with no click at the joins', 'Shows time left while it plays', 'Plays only while this page is open: closing the tab stops the sound'] };

  const KINDS = {
    white: { label: 'White noise (bright hiss, like a fan on high)', about: 'Equal energy at every frequency: bright and hissy. Good for masking voices.' },
    pink: { label: 'Pink noise (softer, like steady rain)', about: 'Energy falls by half each octave: softer and more natural, like rain or wind.' },
    brown: { label: 'Brown noise (deep rumble, like a waterfall)', about: 'Energy falls by a quarter each octave: a deep rumble, like a waterfall or an aeroplane cabin.' }
  };
  const RATE = 44100, LOOP_SEC = 8, XFADE = 4410; // 0.1 s crossfade at the loop point

  /** n noise samples in -1..1 from rand(); same seed, same samples. */
  function noise(kind, n, rand) {
    const out = new Float32Array(n);
    let b0 = 0, b1 = 0, b2 = 0, b3 = 0, b4 = 0, b5 = 0, b6 = 0, last = 0;
    for (let i = 0; i < n; i++) {
      const w = rand() * 2 - 1;
      let x;
      if (kind === 'white') x = w;
      else if (kind === 'pink') {
        // Paul Kellet's refined pink filter (accurate to about ±0.05 dB above 9 Hz at 44.1 kHz).
        b0 = 0.99886 * b0 + w * 0.0555179; b1 = 0.99332 * b1 + w * 0.0750759; b2 = 0.96900 * b2 + w * 0.1538520;
        b3 = 0.86650 * b3 + w * 0.3104856; b4 = 0.55000 * b4 + w * 0.5329522; b5 = -0.7616 * b5 - w * 0.0168980;
        x = (b0 + b1 + b2 + b3 + b4 + b5 + b6 + w * 0.5362) * 0.11;
        b6 = w * 0.115926;
      } else {
        // Brown (red) noise: a leaky running sum of white noise, scaled to a similar loudness.
        last = (last + 0.02 * w) / 1.02;
        x = last * 3.5;
      }
      out[i] = Math.max(-1, Math.min(1, x));
    }
    return out;
  }

  /**
   * Turn n + f samples into an n-sample loop with no click: the first f samples are blended with the f samples
   * that follow the end, so playing out[n - 1] then out[0] continues the noise as if it never looped.
   */
  function loopable(s, n, f, equalPower) {
    const out = s.slice(0, n);
    for (let i = 0; i < f; i++) {
      const t = i / f;
      const a = equalPower ? Math.sqrt(t) : t, b = equalPower ? Math.sqrt(1 - t) : 1 - t;
      out[i] = s[i] * a + s[n + i] * b;
    }
    return out;
  }

  function rms(s) { let t = 0; for (const x of s) t += x * x; return Math.sqrt(t / s.length); }
  /** Lag-1 autocorrelation: near 0 for white noise, near 1 for brown. */
  function lag1(s) {
    let m = 0; for (const x of s) m += x; m /= s.length;
    let num = 0, den = 0;
    for (let i = 0; i < s.length; i++) { const d = s[i] - m; den += d * d; if (i) num += d * (s[i - 1] - m); }
    return num / den;
  }

  const mmss = s => { const x = Math.max(0, Math.ceil(s - 1e-9)); const h = Math.floor(x / 3600), m = Math.floor(x % 3600 / 60); return (h ? h + ':' + String(m).padStart(2, '0') : String(m)) + ':' + String(x % 60).padStart(2, '0'); };

  // ---- live playback (browser only; tests use the clock) ----
  const clock = { now: () => Date.now() };
  let startedAt = null, tick = null, ctx = null, src = null, gain = null, playingKind = null, playingLevel = null, finished = false;
  const hasAudio = () => typeof window !== 'undefined' && !!(window.AudioContext || window.webkitAudioContext);
  function scheduleTick(on) {
    if (typeof window === 'undefined' || !window.SmallRuntime || typeof setTimeout !== 'function') return;
    clearTimeout(tick);
    if (on) tick = setTimeout(() => window.SmallRuntime.run(), 1000);
  }
  function stopSound(fadeSec) {
    if (!src) return;
    const s = src, g = gain;
    src = null; gain = null; playingKind = null;
    try {
      const t = ctx.currentTime;
      g.gain.cancelScheduledValues(t); g.gain.setValueAtTime(g.gain.value, t); g.gain.linearRampToValueAtTime(0, t + fadeSec);
      s.stop(t + fadeSec + 0.05);
    } catch (e) { /* already stopped */ }
  }
  function playSound(kind, level, fadeSec) {
    try {
      const AC = window.AudioContext || window.webkitAudioContext;
      ctx = ctx || new AC();
      if (ctx.state === 'suspended' && ctx.resume) ctx.resume();
      if (src && playingKind === kind) {
        if (playingLevel !== level) { gain.gain.cancelScheduledValues(ctx.currentTime); gain.gain.setTargetAtTime(level, ctx.currentTime, 0.1); playingLevel = level; }
        return true; // same sound: leave it (and any fade-in still running) alone
      }
      stopSound(0.3);
      const n = Math.round(ctx.sampleRate * LOOP_SEC), f = Math.round(ctx.sampleRate * XFADE / RATE);
      const data = loopable(noise(kind, n + f, L.rng()), n, f, kind !== 'brown');
      const buf = ctx.createBuffer(1, n, ctx.sampleRate);
      buf.getChannelData(0).set(data);
      src = ctx.createBufferSource(); src.buffer = buf; src.loop = true;
      gain = ctx.createGain();
      gain.gain.setValueAtTime(0, ctx.currentTime); gain.gain.linearRampToValueAtTime(level, ctx.currentTime + Math.max(0.05, fadeSec));
      src.connect(gain); gain.connect(ctx.destination); src.start();
      playingKind = kind; playingLevel = level;
      return true;
    } catch (e) { return false; }
  }

  const spec = {
    inputs: [
      { id: 'kind', label: 'Sound', type: 'select', value: 'pink', options: Object.keys(KINDS).map(k => ({ value: k, label: KINDS[k].label })) },
      { id: 'volume', label: 'Volume (%)', type: 'number', value: '30' },
      { id: 'minutes', label: 'Stop after (minutes, 0 = until I stop it)', type: 'number', value: '25' },
      { id: 'fade', label: 'Fade in (seconds)', type: 'number', value: '5' },
      { id: 'play', label: 'Play (untick to stop)', type: 'checkbox', value: false, noSave: true }
    ],
    compute(v) {
      const kind = L.choice(KINDS, v.kind, 'sound') && v.kind;
      const volume = L.num(v.volume, 'volume', { min: 1, max: 100 });
      const minutes = L.num(v.minutes, 'minutes', { min: 0, max: 600 });
      const fade = L.num(v.fade, 'fade-in seconds', { min: 0, max: 60 });
      const total = minutes * 60;
      if (total > 0 && fade >= total) L.fail('The fade-in must be shorter than the timer.');
      const level = Math.pow(volume / 100, 2); // squared so the volume steps sound even to the ear
      const info = [
        { label: 'Level', value: `${volume}% (${L.fmt(20 * Math.log10(level), 1)} dB)` },
        { label: 'Timer', value: total ? `${mmss(total)}, then a 3-second fade out` : 'Plays until you untick Play' },
        { label: 'About this sound', value: KINDS[kind].about }
      ];
      const note = 'Sound plays only while this page is open. Keep the volume low: it should mask noise, not drown it. Browsers may need a tap on the page before they allow sound.';
      if (!v.play) {
        startedAt = null; finished = false; scheduleTick(false);
        if (hasAudio()) stopSound(0.5);
        return { items: [{ label: 'Ready', value: 'Tick "Play" to start' }].concat(info), note };
      }
      const now = clock.now();
      if (startedAt === null) startedAt = now;
      const elapsed = (now - startedAt) / 1000;
      if (total && elapsed >= total) {
        if (!finished && hasAudio()) stopSound(3);
        finished = true; scheduleTick(false);
        return { items: [{ label: 'Finished', value: `Played for ${mmss(total)}`, highlight: true }].concat(info.slice(0, 1), [{ label: 'Again?', value: 'Untick and tick Play' }]), note };
      }
      const sounding = hasAudio() ? playSound(kind, level, elapsed < 1 ? fade : 0.2) : false;
      scheduleTick(true);
      const items = [{ label: sounding ? `Playing ${kind} noise` : 'Timer running, but this browser cannot play generated sound', value: total ? `${mmss(total - elapsed)} left` : `${mmss(elapsed)} so far`, highlight: true }].concat(info);
      return {
        items, note,
        bars: total ? [{ label: 'Timer', value: elapsed, max: total, display: `${Math.floor(elapsed / total * 100)}%` }] : undefined
      };
    }
  };
  return { meta, spec, noise, loopable, rms, lag1, clock };
});
