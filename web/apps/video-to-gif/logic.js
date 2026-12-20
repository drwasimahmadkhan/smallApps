(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'video-to-gif', name: 'Video to GIF', tagline: 'Convert short clips to GIF',
    features: ['Turns up to 15 seconds of an MP4, WebM or other video your browser plays into an animated GIF',
      'Choose the start, length, frames per second (5 to 15) and width (160 to 480 px)', 'Palette of 32 to 256 colours, chosen for your clip (median cut)',
      'Loops forever or plays once', 'Shows the exact file size, with a plain warning when the GIF is large', 'Made entirely in your browser: the video is never uploaded']
  };

  const MAX_LENGTH = 15;
  const FPS = { 5: 5, 8: 8, 10: 10, 12: 12, 15: 15 };
  const WIDTHS = { 160: 160, 240: 240, 320: 320, 400: 400, 480: 480 };
  const COLORS = { 32: 32, 64: 64, 128: 128, 256: 256 };

  /** Frame times: start, start + 1/fps, … for the length, cut short where the video ends. */
  function frameTimes(start, length, fps, duration) {
    const room = duration - start;
    const n = Math.max(1, Math.min(Math.round(length * fps), Math.floor(room * fps + 1e-9)));
    const out = [];
    for (let i = 0; i < n; i++) out.push(Math.round((start + i / fps) * 1e6) / 1e6);
    return out;
  }

  function sizeWarning(bytes) {
    if (bytes > 8 * 1048576) return 'Very large for a GIF: it will load slowly and many sites and chat apps refuse files this big. Lower the width, frames per second or length.';
    if (bytes > 3 * 1048576) return 'Large for a GIF: it may load slowly on phones. A smaller width or fewer frames per second makes it much smaller.';
    return '';
  }

  const spec = {
    button: 'Make GIF',
    inputs: [
      { id: 'clip', label: 'Video file', type: 'video', wide: true },
      { id: 'start', label: 'Start (seconds or m:ss)', type: 'text', value: '0' },
      { id: 'length', label: 'Length (seconds, up to 15)', type: 'number', value: '3' },
      { id: 'fps', label: 'Frames per second', type: 'select', value: '10', options: [5, 8, 10, 12, 15].map(n => ({ value: String(n), label: n + ' fps' + (n === 10 ? ' (smooth enough, smaller)' : n === 15 ? ' (smoothest, largest)' : '') })) },
      { id: 'width', label: 'Width', type: 'select', value: '320', options: [160, 240, 320, 400, 480].map(n => ({ value: String(n), label: n + ' px' })) },
      { id: 'colors', label: 'Colours', type: 'select', value: '256', options: [{ value: '256', label: '256 (best)' }, { value: '128', label: '128' }, { value: '64', label: '64 (smaller)' }, { value: '32', label: '32 (smallest, banded)' }] },
      { id: 'loop', label: 'Loop forever', type: 'checkbox', value: true }
    ],
    compute(v) {
      const fps = L.choice(FPS, v.fps, 'frame rate');
      const maxW = L.choice(WIDTHS, v.width, 'width');
      const colors = L.choice(COLORS, v.colors, 'number of colours');
      const length = L.num(v.length, 'the length', { min: 0.1, max: MAX_LENGTH });
      const start = L.parseTime(v.start, 'the start', { blank: 0 });
      const vid = L.videoInput(v.clip, 'this video');
      if (!vid) {
        return { items: [{ label: 'Video', value: 'Choose a video file above, then press Make GIF' }, { label: 'Longest GIF', value: MAX_LENGTH + ' seconds' }, { label: 'Tip', value: '3 to 5 seconds at 320 px stays small' }],
          note: 'The GIF is made in your browser; nothing is uploaded. GIFs have no sound and at most 256 colours, so they look grainier than the video.' };
      }
      if (start >= vid.duration) L.fail(`The start (${L.fmtTime(start)}) is at or after the end of the video, which is ${L.fmtTime(vid.duration, 2)} long.`);
      const times = frameTimes(start, length, fps, vid.duration);
      const w = Math.min(maxW, vid.width);
      const h = Math.max(1, Math.round(vid.height * w / vid.width));
      const real = times.length / fps;
      const items = [
        { label: 'GIF', value: L.fmt(w, 0) + ' × ' + L.fmt(h, 0) + ' px, ' + times.length + ' frames at ' + fps + ' fps' },
        { label: 'Clip', value: L.fmtTime(start, 2) + ' to ' + L.fmtTime(start + real, 2) + ' (' + L.fmt(real, 2) + ' s)' },
        { label: 'Colours', value: 'up to ' + colors }
      ];
      const notes = [];
      if (real < length - 1e-9) notes.push(`The video ends at ${L.fmtTime(vid.duration, 2)}, so the GIF is ${L.fmt(real, 2)} s long, not ${L.fmt(length, 2)} s.`);
      const frames = L.videoFrames(vid, times, w, h);
      if (!frames) return { grab: L.grabRequest('clip', times, w, h), items, note: notes.join(' ') };
      const bytes = L.encodeGif(frames, { colors, delays: L.gifDelays(times.length, fps), loop: v.loop !== false });
      const warn = sizeWarning(bytes.length);
      items.unshift({ label: 'File size', value: L.fileSize(bytes.length) + (warn ? ' (large)' : '') });
      if (warn) notes.unshift(warn);
      notes.push('GIF frame delays are counted in hundredths of a second, so ' + fps + ' fps plays as ' + (100 % fps ? 'a mix of ' + Math.floor(100 / fps) + ' and ' + Math.ceil(100 / fps) + ' hundredths per frame' : (100 / fps) + ' hundredths per frame') + '. No sound is kept.');
      const base = String(vid.name || 'video').replace(/\.[A-Za-z0-9]{1,5}$/, '');
      return {
        items,
        files: [{ label: 'GIF', filename: L.mediaFilename(base, 'gif'), mime: 'image/gif', bytes, preview: 'image', alt: 'The animated GIF', caption: L.fmt(w, 0) + ' × ' + L.fmt(h, 0) + ' px · ' + L.fmt(real, 2) + ' s' + (v.loop !== false ? ' · loops' : ' · plays once') }],
        note: notes.join(' ')
      };
    }
  };

  return { meta, spec, frameTimes, sizeWarning };
});
